"""Symbol search and resolution response schemas."""

from pydantic import BaseModel
from app.symbols.normalizer import SymbolInfo


class SymbolSearchData(BaseModel):
    """Multi-market symbol search response."""

    query: str
    results: list[SymbolInfo]
