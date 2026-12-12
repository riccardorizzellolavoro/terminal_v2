"""Official SEC EDGAR API adapter with compliant User-Agent header."""

from __future__ import annotations

import re
import time
from typing import Any

from bs4 import BeautifulSoup
import httpx

from app.models.sec import SecExcerptData, SecFiling, SecFilingsData
from app.providers.base import SecFilingsProvider


ACCESSION_RE = re.compile(r"^[0-9-]+$")
DOC_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class SecEdgarProvider(SecFilingsProvider):
    """Fetches company CIKs, 10-K/10-Q/8-K filings, and plain-text excerpts from SEC EDGAR."""

    name = "sec_edgar"
    capabilities = {"sec"}

    def __init__(self, user_agent: str, timeout: float = 12.0) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self._ticker_map: dict[str, tuple[str, str]] = {}
        self._ticker_map_loaded_at: float = 0.0

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": "application/json, text/html, */*",
        }

    async def _ensure_ticker_map(self, client: httpx.AsyncClient) -> dict[str, tuple[str, str]]:
        now = time.monotonic()
        if self._ticker_map and (now - self._ticker_map_loaded_at) < 43200:
            return self._ticker_map

        resp = await client.get(
            "https://www.sec.gov/files/company_tickers.json",
            headers=self._headers(),
        )
        resp.raise_for_status()
        raw: dict[str, Any] = resp.json()

        mapping: dict[str, tuple[str, str]] = {}
        for entry in raw.values():
            if not isinstance(entry, dict):
                continue
            ticker = str(entry.get("ticker", "")).strip().upper()
            cik_num = entry.get("cik_str")
            title = str(entry.get("title", "")).strip()
            if ticker and cik_num is not None:
                mapping[ticker] = (str(cik_num).zfill(10), title)

        self._ticker_map = mapping
        self._ticker_map_loaded_at = now
        return self._ticker_map

    async def get_filings(
        self,
        symbol: str,
        forms: tuple[str, ...] = ("10-K", "10-Q", "8-K"),
        limit: int = 20,
    ) -> SecFilingsData:
        sym = symbol.strip().upper()
        requested_forms = {f.strip().upper() for f in forms if f.strip()}

        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            ticker_map = await self._ensure_ticker_map(client)
            if sym not in ticker_map:
                raise ValueError(f"No SEC CIK mapping found for {sym}")

            cik_padded, entity_name = ticker_map[sym]
            sub_resp = await client.get(
                f"https://data.sec.gov/submissions/CIK{cik_padded}.json",
                headers=self._headers(),
            )
            sub_resp.raise_for_status()
            data = sub_resp.json()

        entity_name = str(data.get("name") or entity_name or sym)
        recent = (data.get("filings") or {}).get("recent") or {}
        accession_list = recent.get("accessionNumber") or []
        form_list = recent.get("form") or []
        filing_date_list = recent.get("filingDate") or []
        report_date_list = recent.get("reportDate") or []
        primary_doc_list = recent.get("primaryDocument") or []
        desc_list = recent.get("primaryDocDescription") or []

        cik_int = str(int(cik_padded))
        filings: list[SecFiling] = []

        total_rows = min(len(accession_list), len(form_list), len(filing_date_list), len(primary_doc_list))
        for i in range(total_rows):
            form = str(form_list[i]).strip().upper()
            if requested_forms and form not in requested_forms:
                continue
            acc_num = str(accession_list[i]).strip()
            primary_doc = str(primary_doc_list[i]).strip()
            if not acc_num or not primary_doc:
                continue

            acc_nodash = acc_num.replace("-", "")
            url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{primary_doc}"
            report_date = str(report_date_list[i]).strip() if i < len(report_date_list) and report_date_list[i] else None
            description = str(desc_list[i]).strip() if i < len(desc_list) and desc_list[i] else form

            filings.append(
                SecFiling(
                    accession_number=acc_num,
                    form=form,
                    filing_date=str(filing_date_list[i]).strip(),
                    report_date=report_date,
                    description=description,
                    primary_document=primary_doc,
                    url=url,
                )
            )
            if len(filings) >= limit:
                break

        return SecFilingsData(
            symbol=sym,
            cik=cik_padded,
            entity_name=entity_name,
            filings=filings,
        )

    async def get_filing_excerpt(
        self,
        symbol: str,
        accession_number: str,
        primary_document: str,
        max_chars: int = 12000,
    ) -> SecExcerptData:
        sym = symbol.strip().upper()
        acc = accession_number.strip()
        doc = primary_document.strip()
        if not ACCESSION_RE.match(acc) or not DOC_NAME_RE.match(doc) or ".." in doc:
            raise ValueError("Invalid accession_number or document filename")

        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            ticker_map = await self._ensure_ticker_map(client)
            if sym not in ticker_map:
                raise ValueError(f"No SEC CIK mapping found for {sym}")
            cik_padded, _ = ticker_map[sym]
            cik_int = str(int(cik_padded))
            acc_nodash = acc.replace("-", "")
            url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{doc}"

            resp = await client.get(url, headers=self._headers())
            resp.raise_for_status()
            raw_html = resp.text

        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        cleaned = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
        truncated = len(cleaned) > max_chars
        excerpt = cleaned[:max_chars]

        return SecExcerptData(
            symbol=sym,
            cik=cik_padded,
            accession_number=acc,
            primary_document=doc,
            url=url,
            text=excerpt,
            truncated=truncated,
        )
