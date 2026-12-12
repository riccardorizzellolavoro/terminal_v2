"""Common API response envelope and cache metadata schemas."""

from typing import Generic, TypeVar
from pydantic import BaseModel

T = TypeVar("T")


class CacheMeta(BaseModel):
    """Provenance, freshness, and stale fallback metadata for every data response."""

    provider: str
    fetched_at: str
    expires_at: str
    cache_hit: bool = False
    stale: bool = False
    stale_reason: str | None = None
    content_hash: str


class ApiResponse(BaseModel, Generic[T]):
    """Uniform API response wrapper."""

    data: T
    meta: CacheMeta
