"""Optional BYOK AI Analyst schemas grounded across all asset classes."""

from typing import Any, Literal
from pydantic import BaseModel, Field


class AnalystContext(BaseModel):
    """Grounded terminal data attached to an AI Analyst prompt."""

    quote: dict[str, Any] | None = None
    technicals: dict[str, Any] | None = None
    fundamentals: dict[str, Any] | None = None
    asset_profile: dict[str, Any] | None = None
    sec_excerpt: str | None = None
    sec_meta: dict[str, Any] | None = None


class AnalystQueryRequest(BaseModel):
    """Request payload for optional BYOK AI analysis."""

    question: str = Field(..., min_length=1, max_length=4000)
    ticker: str = Field(..., min_length=1, max_length=32)
    category: str = "STOCK"
    provider: Literal["openai", "anthropic", "gemini"] = "openai"
    model: str | None = None
    api_key: str | None = None
    context: AnalystContext = Field(default_factory=AnalystContext)


class AnalystQueryResponse(BaseModel):
    """AI Analyst answer with transparency on grounded sources."""

    answer: str
    provider: str
    model: str
    context_sources_used: list[str]
