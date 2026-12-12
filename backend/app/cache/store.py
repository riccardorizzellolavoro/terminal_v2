"""Cache-aside SQLite store with SHA-256 hashing, singleflight coalescing, stale fallback, and snapshot replay."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import inspect
import json
from typing import Any, Callable

from app.db import Database
from app.models.common import CacheMeta


class UpstreamUnavailableError(Exception):
    """Raised when an upstream provider fails and no cached snapshot exists."""


def _parse_iso(ts: str) -> datetime:
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    return datetime.fromisoformat(ts)


def _format_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def compute_content_hash(payload: Any) -> tuple[str, str]:
    """Serialize payload deterministically and return (payload_json, sha256_hex)."""
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    content_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
    return payload_json, content_hash


class CacheStore:
    """SQLite-backed cache with singleflight request coalescing and stale-on-failure fallback."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._key_locks: dict[str, asyncio.Lock] = {}

    async def get_or_fetch(
        self,
        *,
        cache_key: str,
        category: str,
        provider_name: str,
        fetcher: Callable[[], Any],
        ttl_seconds: int,
        force_refresh: bool = False,
    ) -> tuple[Any, CacheMeta]:
        """Return fresh cached data, fetch from upstream (singleflight per key), or fall back to STALE cache."""
        lock = self._key_locks.setdefault(cache_key, asyncio.Lock())
        async with lock:
            now = datetime.now(timezone.utc)
            existing = self._get_entry(cache_key)

            if existing is not None and not force_refresh:
                expires_at = _parse_iso(existing["expires_at"])
                if now < expires_at:
                    payload = json.loads(existing["payload_json"])
                    return payload, CacheMeta(
                        provider=existing["provider"],
                        fetched_at=existing["fetched_at"],
                        expires_at=existing["expires_at"],
                        cache_hit=True,
                        stale=False,
                        stale_reason=None,
                        content_hash=existing["content_hash"],
                    )

            try:
                result = fetcher()
                if inspect.isawaitable(result):
                    result = await result

                actual_provider = provider_name
                payload = result
                if (
                    isinstance(result, tuple)
                    and len(result) == 2
                    and isinstance(result[1], str)
                ):
                    payload, actual_provider = result

                fetched_at_dt = datetime.now(timezone.utc)
                expires_at_dt = fetched_at_dt + timedelta(seconds=max(1, ttl_seconds))
                fetched_at_iso = _format_iso(fetched_at_dt)
                expires_at_iso = _format_iso(expires_at_dt)

                payload_json, content_hash = compute_content_hash(payload)
                self._save_fresh_entry(
                    cache_key=cache_key,
                    category=category,
                    provider=actual_provider,
                    payload_json=payload_json,
                    content_hash=content_hash,
                    fetched_at=fetched_at_iso,
                    expires_at=expires_at_iso,
                )

                return json.loads(payload_json), CacheMeta(
                    provider=actual_provider,
                    fetched_at=fetched_at_iso,
                    expires_at=expires_at_iso,
                    cache_hit=False,
                    stale=False,
                    stale_reason=None,
                    content_hash=content_hash,
                )
            except Exception as exc:
                reason = f"{type(exc).__name__}: {exc}"[:240]
                if existing is not None:
                    self._mark_error(cache_key, reason)
                    payload = json.loads(existing["payload_json"])
                    return payload, CacheMeta(
                        provider=existing["provider"],
                        fetched_at=existing["fetched_at"],
                        expires_at=existing["expires_at"],
                        cache_hit=True,
                        stale=True,
                        stale_reason=reason,
                        content_hash=existing["content_hash"],
                    )
                raise UpstreamUnavailableError(reason) from exc

    def _get_entry(self, cache_key: str) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM cache_entries WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
            return dict(row) if row is not None else None

    def get_cached_payload(self, cache_key: str) -> tuple[Any, CacheMeta] | None:
        """Read cached payload directly without hitting upstream."""
        existing = self._get_entry(cache_key)
        if existing is None:
            return None
        now = datetime.now(timezone.utc)
        is_expired = now >= _parse_iso(existing["expires_at"])
        return json.loads(existing["payload_json"]), CacheMeta(
            provider=existing["provider"],
            fetched_at=existing["fetched_at"],
            expires_at=existing["expires_at"],
            cache_hit=True,
            stale=is_expired or bool(existing.get("last_error")),
            stale_reason=existing.get("last_error") or ("TTL expired" if is_expired else None),
            content_hash=existing["content_hash"],
        )

    def _save_fresh_entry(
        self,
        *,
        cache_key: str,
        category: str,
        provider: str,
        payload_json: str,
        content_hash: str,
        fetched_at: str,
        expires_at: str,
    ) -> None:
        with self.db._lock:
            with self.db.connection() as conn:
                conn.execute(
                    """
                    INSERT INTO cache_entries (
                        cache_key, category, provider, payload_json,
                        content_hash, fetched_at, expires_at, last_error
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        category = excluded.category,
                        provider = excluded.provider,
                        payload_json = excluded.payload_json,
                        content_hash = excluded.content_hash,
                        fetched_at = excluded.fetched_at,
                        expires_at = excluded.expires_at,
                        last_error = NULL
                    """,
                    (
                        cache_key,
                        category,
                        provider,
                        payload_json,
                        content_hash,
                        fetched_at,
                        expires_at,
                    ),
                )

                latest_snap = conn.execute(
                    """
                    SELECT content_hash FROM snapshot_history
                    WHERE cache_key = ?
                    ORDER BY id DESC LIMIT 1
                    """,
                    (cache_key,),
                ).fetchone()

                if latest_snap is None or latest_snap["content_hash"] != content_hash:
                    conn.execute(
                        """
                        INSERT INTO snapshot_history (
                            cache_key, category, provider, payload_json, content_hash, captured_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            cache_key,
                            category,
                            provider,
                            payload_json,
                            content_hash,
                            fetched_at,
                        ),
                    )

    def _mark_error(self, cache_key: str, reason: str) -> None:
        with self.db._lock:
            with self.db.connection() as conn:
                conn.execute(
                    "UPDATE cache_entries SET last_error = ? WHERE cache_key = ?",
                    (reason, cache_key),
                )

    def list_snapshots(self, cache_key: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        """List recent historical snapshots for replay inspection."""
        with self.db.connection() as conn:
            if cache_key:
                rows = conn.execute(
                    """
                    SELECT id, cache_key, category, provider, content_hash, captured_at
                    FROM snapshot_history
                    WHERE cache_key = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (cache_key, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, cache_key, category, provider, content_hash, captured_at
                    FROM snapshot_history
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_snapshot(self, snapshot_id: int) -> dict[str, Any] | None:
        """Return a specific historical snapshot payload by ID."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM snapshot_history WHERE id = ?",
                (snapshot_id,),
            ).fetchone()
            if row is None:
                return None
            item = dict(row)
            item["payload"] = json.loads(item.pop("payload_json"))
            return item
