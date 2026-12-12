"""Unit tests for deterministic news normalization, deduplication, and ranking."""

from datetime import datetime, timezone

from app.models.news import RawNewsItem
from app.services.news_engine import deduplicate_and_rank, normalize_title


def test_normalize_strips_wire_prefixes():
    norm, tokens = normalize_title("UPDATE 2-Apple unveils new silicon chips for AI Macs")
    assert not norm.startswith("update")
    assert "apple" in tokens
    assert "silicon" in tokens


def test_deduplication_keeps_highest_tier_source():
    now = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)
    items = [
        RawNewsItem(
            title="Yahoo: Apple beats Q4 earnings expectations on Services strength",
            url="https://yahoo.example/1",
            source="Yahoo Finance",
            tier=3,
            weight=0.70,
            published_at="2026-12-12T17:30:00Z",
        ),
        RawNewsItem(
            title="EXCLUSIVE-Apple beats Q4 earnings expectations on Services strength",
            url="https://ft.example/1",
            source="FT Markets",
            tier=1,
            weight=1.00,
            published_at="2026-12-12T17:15:00Z",
        ),
        RawNewsItem(
            title="UPDATE 1-Apple beats Q4 earnings expectations on Services",
            url="https://cnbc.example/1",
            source="CNBC Markets",
            tier=2,
            weight=0.85,
            published_at="2026-12-12T17:20:00Z",
        ),
        RawNewsItem(
            title="Crude oil falls 2% after surprise inventory build",
            url="https://cnbc.example/oil",
            source="CNBC Markets",
            tier=2,
            weight=0.85,
            published_at="2026-12-12T17:45:00Z",
        ),
    ]

    result = deduplicate_and_rank(items, now_utc=now)
    assert result.total_ingested == 4
    assert result.total_deduplicated == 2
    assert len(result.articles) == 2

    apple_article = next(a for a in result.articles if "Apple" in a.title)
    assert apple_article.source == "FT Markets"
    assert apple_article.tier == 1
    assert apple_article.duplicate_count == 2
    assert apple_article.other_sources == ["CNBC Markets", "Yahoo Finance"]
    # Tier 1 + 2 dups outranks Tier 2 oil headline
    assert result.articles[0].id == apple_article.id


def test_ticker_filter_prioritizes_matching_articles():
    now = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)
    items = [
        RawNewsItem(
            title="NVDA expands data center GPU roadmap",
            url="https://example.com/nvda",
            source="CNBC Markets",
            tier=2,
            weight=0.85,
            published_at="2026-12-12T17:00:00Z",
        ),
        RawNewsItem(
            title="European bond yields steady",
            url="https://example.com/bonds",
            source="FT Markets",
            tier=1,
            weight=1.0,
            published_at="2026-12-12T17:50:00Z",
        ),
    ]
    filtered = deduplicate_and_rank(items, ticker="NVDA", now_utc=now)
    assert len(filtered.articles) == 1
    assert "NVDA" in filtered.articles[0].title
