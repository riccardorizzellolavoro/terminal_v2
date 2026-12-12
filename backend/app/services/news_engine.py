"""100% algorithmic news deduplicator and source-tier ranker (zero LLM calls)."""

from __future__ import annotations

from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import math
import re

from app.models.news import NewsArticle, NewsFeedData, RawNewsItem


WIRE_PREFIX_RE = re.compile(
    r"^(?:update\s*\d*\s*[-:]|corrected\s*[-:]|exclusive\s*[-:]|breaking\s*[-:]|rpt\s*[-:]|wrapup\s*\d*\s*[-:]|factbox\s*[-:])\s*",
    re.IGNORECASE,
)
NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "have", "in", "into", "is", "it", "its", "of", "on", "or", "over", "s",
    "says", "that", "the", "to", "us", "with", "will", "amid", "after", "ahead",
}


def normalize_title(title: str) -> tuple[str, set[str]]:
    """Normalize headline text and extract significant tokens for similarity clustering."""
    cleaned = WIRE_PREFIX_RE.sub("", title.strip())
    cleaned = cleaned.lower()
    cleaned = NON_ALNUM_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    tokens = {tok for tok in cleaned.split() if tok not in STOPWORDS and len(tok) > 1}
    if not tokens:
        tokens = set(cleaned.split())
    return cleaned, tokens


def compute_similarity(
    norm_a: str,
    tokens_a: set[str],
    norm_b: str,
    tokens_b: set[str],
) -> float:
    """Compute combined token Jaccard + SequenceMatcher similarity in [0.0, 1.0]."""
    if not norm_a or not norm_b:
        return 0.0
    union = tokens_a | tokens_b
    jaccard = (len(tokens_a & tokens_b) / len(union)) if union else 0.0
    seq = SequenceMatcher(None, norm_a, norm_b).ratio()
    return 0.5 * jaccard + 0.5 * seq


def _parse_dt(iso_str: str) -> datetime:
    text = iso_str[:-1] + "+00:00" if iso_str.endswith("Z") else iso_str
    try:
        dt = datetime.fromisoformat(text)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _article_id(title: str, url: str) -> str:
    return hashlib.sha256(f"{title}|{url}".encode("utf-8")).hexdigest()[:16]


def deduplicate_and_rank(
    items: list[RawNewsItem],
    *,
    ticker: str | None = None,
    similarity_threshold: float = 0.62,
    limit: int = 40,
    now_utc: datetime | None = None,
) -> NewsFeedData:
    """Cluster near-duplicate headlines, choose highest-reliability canonical source, and rank."""
    if not items:
        return NewsFeedData(articles=[], total_ingested=0, total_deduplicated=0)

    ref_now = now_utc or datetime.now(timezone.utc)
    ticker_upper = ticker.strip().upper() if ticker else None

    # Sort deterministically before clustering: best tier first, then newest timestamp, then title
    prepared = []
    for item in items:
        norm_title, tokens = normalize_title(item.title)
        dt = _parse_dt(item.published_at)
        prepared.append((item, norm_title, tokens, dt))

    prepared.sort(key=lambda entry: (entry[0].tier, -entry[3].timestamp(), entry[0].title))

    clusters: list[dict] = []
    for item, norm_title, tokens, dt in prepared:
        matched_cluster = None
        for cluster in clusters:
            time_diff_hours = abs((dt - cluster["canonical_dt"]).total_seconds()) / 3600.0
            if time_diff_hours > 48.0:
                continue
            sim = compute_similarity(
                norm_title,
                tokens,
                cluster["norm_title"],
                cluster["tokens"],
            )
            if sim >= similarity_threshold:
                matched_cluster = cluster
                break

        if matched_cluster is None:
            clusters.append(
                {
                    "canonical": item,
                    "canonical_dt": dt,
                    "norm_title": norm_title,
                    "tokens": tokens,
                    "other_sources": set(),
                    "duplicate_count": 0,
                }
            )
        else:
            matched_cluster["duplicate_count"] += 1
            if item.source != matched_cluster["canonical"].source:
                matched_cluster["other_sources"].add(item.source)

    articles: list[NewsArticle] = []
    for cluster in clusters:
        canon: RawNewsItem = cluster["canonical"]
        dt: datetime = cluster["canonical_dt"]
        age_hours = max(0.0, (ref_now - dt).total_seconds() / 3600.0)
        recency_bonus = 50.0 * math.exp(-age_hours / 12.0)
        dup_bonus = min(cluster["duplicate_count"] * 4.0, 16.0)

        ticker_boost = 0.0
        if ticker_upper:
            haystack = f"{canon.title} {canon.summary}".upper()
            if re.search(rf"\b{re.escape(ticker_upper)}\b", haystack):
                ticker_boost = 45.0

        score = round(canon.weight * 100.0 + recency_bonus + dup_bonus + ticker_boost, 2)

        articles.append(
            NewsArticle(
                id=_article_id(canon.title, canon.url),
                title=canon.title,
                url=canon.url,
                source=canon.source,
                tier=canon.tier,
                published_at=canon.published_at,
                summary=canon.summary,
                duplicate_count=cluster["duplicate_count"],
                other_sources=sorted(cluster["other_sources"]),
                score=score,
            )
        )

    if ticker_upper:
        matching = [
            a for a in articles
            if re.search(rf"\b{re.escape(ticker_upper)}\b", f"{a.title} {a.summary}".upper())
        ]
        if matching:
            articles = matching

    articles.sort(key=lambda a: (-a.score, a.tier, a.title))
    return NewsFeedData(
        articles=articles[:limit],
        total_ingested=len(items),
        total_deduplicated=len(clusters),
    )
