"""Categorized multi-asset SQLite watchlist CRUD and batch TradingView quote enrichment."""

from fastapi import APIRouter, HTTPException, Query, Request

from app.db import utc_now_iso
from app.models.watchlist import WatchlistCreateRequest, WatchlistItemWithQuote
from app.symbols.normalizer import clean_raw_symbol


router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[WatchlistItemWithQuote])
async def list_watchlist(
    request: Request,
    category: str | None = Query(default=None),
    refresh_quotes: bool = Query(default=True),
) -> list[WatchlistItemWithQuote]:
    db = request.app.state.db
    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings

    with db.connection() as conn:
        if category and category.upper() != "ALL":
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT symbol, exchange, ticker, asset_class, label, sort_order, added_at
                    FROM watchlist_items
                    WHERE UPPER(asset_class) = UPPER(?)
                    ORDER BY sort_order ASC, added_at ASC
                    """,
                    (category.strip(),),
                ).fetchall()
            ]
        else:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT symbol, exchange, ticker, asset_class, label, sort_order, added_at
                    FROM watchlist_items
                    ORDER BY sort_order ASC, added_at ASC
                    """
                ).fetchall()
            ]

    if not rows:
        return []

    quotes_map: dict[str, dict] = {}
    quotes_stale = False
    symbols = [r["symbol"] for r in rows]
    cache_key = f"watchlist:quotes:{','.join(sorted(symbols))}"

    if refresh_quotes:
        try:
            payload, meta = await cache.get_or_fetch(
                cache_key=cache_key,
                category="quote",
                provider_name="tradingview",
                fetcher=lambda: registry.fetch_watchlist_quotes_with_fallback(symbols, db),
                ttl_seconds=settings.ttls.get("quote", 60),
                force_refresh=False,
            )
            quotes_map = payload.get("quotes", {})
            quotes_stale = meta.stale
        except Exception:
            quotes_map = {}
            quotes_stale = True
    else:
        cached = cache.get_cached_payload(cache_key)
        if cached is not None:
            payload, meta = cached
            quotes_map = payload.get("quotes", {})
            quotes_stale = meta.stale

    enriched: list[WatchlistItemWithQuote] = []
    for r in rows:
        q = quotes_map.get(r["symbol"], {})
        enriched.append(
            WatchlistItemWithQuote(
                symbol=r["symbol"],
                exchange=r.get("exchange") or "",
                ticker=r.get("ticker") or "",
                asset_class=r["asset_class"],
                label=r["label"] or q.get("name"),
                sort_order=r["sort_order"],
                added_at=r["added_at"],
                price=q.get("price"),
                change=q.get("change"),
                change_pct=q.get("change_pct"),
                currency=q.get("currency", "USD"),
                rsi=q.get("rsi"),
                rating_label=q.get("rating_label"),
                stale=quotes_stale,
            )
        )
    return enriched


@router.post("", response_model=WatchlistItemWithQuote, status_code=201)
async def add_watchlist_item(
    body: WatchlistCreateRequest,
    request: Request,
) -> WatchlistItemWithQuote:
    try:
        cleaned = clean_raw_symbol(body.symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db = request.app.state.db
    registry = request.app.state.registry
    info = await registry.resolve_symbol(cleaned, db)
    asset_class = (body.asset_class or info.category).upper()
    label = body.label or info.description
    now = utc_now_iso()

    with db._lock:
        with db.connection() as conn:
            existing = conn.execute(
                """
                SELECT symbol, exchange, ticker, asset_class, label, sort_order, added_at
                FROM watchlist_items WHERE symbol = ?
                """,
                (info.tv_symbol,),
            ).fetchone()
            if existing is not None:
                return WatchlistItemWithQuote(**dict(existing))

            max_order = conn.execute(
                "SELECT COALESCE(MAX(sort_order), -1) FROM watchlist_items"
            ).fetchone()[0]
            sort_order = int(max_order) + 1
            conn.execute(
                """
                INSERT INTO watchlist_items (symbol, exchange, ticker, asset_class, label, sort_order, added_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    info.tv_symbol,
                    info.exchange,
                    info.ticker,
                    asset_class,
                    label,
                    sort_order,
                    now,
                ),
            )

    return WatchlistItemWithQuote(
        symbol=info.tv_symbol,
        exchange=info.exchange,
        ticker=info.ticker,
        asset_class=asset_class,
        label=label,
        sort_order=sort_order,
        added_at=now,
    )


@router.delete("/{symbol:path}")
async def remove_watchlist_item(symbol: str, request: Request) -> dict:
    try:
        cleaned = clean_raw_symbol(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db = request.app.state.db
    with db._lock:
        with db.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM watchlist_items WHERE symbol = ? OR ticker = ?",
                (cleaned, cleaned),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail=f"{cleaned} not found in watchlist")

    return {"deleted": cleaned}
