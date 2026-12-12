"""Application configuration, TTLs, rate limits, and RSS source reliability tiers."""

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

DEFAULT_RSS_FEEDS: list[dict] = [
    {
        "name": "SEC Press Releases",
        "url": "https://www.sec.gov/news/pressreleases.rss",
        "tier": 1,
        "weight": 1.0,
    },
    {
        "name": "FT Markets",
        "url": "https://www.ft.com/markets?format=rss",
        "tier": 1,
        "weight": 1.0,
    },
    {
        "name": "CNBC Top News",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
        "tier": 1,
        "weight": 1.0,
    },
    {
        "name": "CNBC Markets",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069",
        "tier": 2,
        "weight": 0.85,
    },
    {
        "name": "CNBC Finance",
        "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
        "tier": 2,
        "weight": 0.85,
    },
    {
        "name": "WSJ Markets",
        "url": "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain",
        "tier": 2,
        "weight": 0.85,
    },
    {
        "name": "MarketWatch",
        "url": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "tier": 3,
        "weight": 0.70,
    },
    {
        "name": "Yahoo Finance",
        "url": "https://finance.yahoo.com/news/rssindex",
        "tier": 3,
        "weight": 0.70,
    },
]

DEFAULT_TTLS: dict[str, int] = {
    "search": 600,
    "screener": 60,
    "asset": 60,
    "quote": 60,
    "chart_1D": 60,
    "chart_1W": 300,
    "chart_1M": 300,
    "chart_1Y": 3600,
    "chart_5Y": 3600,
    "fundamentals": 43200,
    "sec": 3600,
    "sec_excerpt": 86400,
    "macro": 300,
    "news": 300,
}


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or optional .env files."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    opendesk_db_path: Path = Field(default=BASE_DIR / "data" / "opendesk.db")
    sec_user_agent: str = Field(
        default="OpenDeskTerminal/1.0 (contact@opendesk.local)"
    )
    http_timeout: float = Field(default=12.0)
    tv_min_interval_seconds: float = Field(default=0.15)

    # Optional BYOK keys from .env (strictly optional)
    openai_api_key: str | None = Field(default=None)
    anthropic_api_key: str | None = Field(default=None)
    gemini_api_key: str | None = Field(default=None)

    ttls: dict[str, int] = Field(default_factory=lambda: dict(DEFAULT_TTLS))
    rss_feeds: list[dict] = Field(default_factory=lambda: list(DEFAULT_RSS_FEEDS))
