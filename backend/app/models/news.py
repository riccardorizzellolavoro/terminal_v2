"""News feed and deterministic deduplication schemas."""

from pydantic import BaseModel


class RawNewsItem(BaseModel):
    """Raw RSS/Atom item emitted by a news provider before deduplication."""

    title: str
    url: str
    source: str
    tier: int
    weight: float
    published_at: str
    summary: str = ""


class NewsArticle(BaseModel):
    """Deduplicated, ranked news article returned to the terminal UI."""

    id: str
    title: str
    url: str
    source: str
    tier: int
    published_at: str
    summary: str = ""
    duplicate_count: int = 0
    other_sources: list[str] = []
    score: float


class NewsFeedData(BaseModel):
    """Aggregated news response with ingestion/deduplication counts."""

    articles: list[NewsArticle]
    total_ingested: int
    total_deduplicated: int
