"""SEC EDGAR filings and graceful non-US/non-equity overview schemas."""

from typing import Any
from pydantic import BaseModel


class SecFiling(BaseModel):
    """Metadata and direct EDGAR URL for a single SEC filing."""

    accession_number: str
    form: str
    filing_date: str
    report_date: str | None = None
    description: str | None = None
    primary_document: str
    url: str


class SecFilingsData(BaseModel):
    """Recent SEC EDGAR filings for US equities, or asset-class overview otherwise."""

    symbol: str
    tv_symbol: str = ""
    category: str = "STOCK"
    sec_eligible: bool = True
    cik: str = ""
    entity_name: str = ""
    filings: list[SecFiling] = []
    asset_note: str | None = None
    market_overview: dict[str, Any] | None = None


class SecExcerptData(BaseModel):
    """Cleaned plain-text excerpt of an SEC filing for AI grounding."""

    symbol: str
    cik: str
    accession_number: str
    primary_document: str
    url: str
    text: str
    truncated: bool = False
