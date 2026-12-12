"""Public FRED CSV macroeconomic indicator adapter (zero API keys required)."""

from __future__ import annotations

import asyncio
import csv
import io

import httpx

from app.models.macro import MacroData, MacroIndicator, MacroPoint
from app.providers.base import MacroProvider


FRED_SERIES = [
    ("DGS10", "US 10Y Treasury", "%"),
    ("DGS2", "US 2Y Treasury", "%"),
    ("DFF", "Effective Fed Funds", "%"),
    ("CPIAUCSL", "US CPI YoY", "%"),
]


def parse_fred_csv(csv_text: str) -> list[MacroPoint]:
    """Parse FRED CSV text, skipping missing '.' observations."""
    reader = csv.reader(io.StringIO(csv_text.strip()))
    rows = list(reader)
    if len(rows) <= 1:
        return []

    points: list[MacroPoint] = []
    for row in rows[1:]:
        if len(row) < 2:
            continue
        date_str = row[0].strip()
        val_str = row[1].strip()
        if not date_str or not val_str or val_str == ".":
            continue
        try:
            val = float(val_str)
        except ValueError:
            continue
        points.append(MacroPoint(date=date_str, value=round(val, 4)))
    return points


def compute_cpi_yoy(points: list[MacroPoint]) -> list[MacroPoint]:
    """Convert monthly CPI index levels into YoY percentage change points."""
    if len(points) <= 12:
        return []
    yoy_points: list[MacroPoint] = []
    for i in range(12, len(points)):
        prev = points[i - 12].value
        curr = points[i].value
        if prev > 0:
            yoy = ((curr / prev) - 1.0) * 100.0
            yoy_points.append(MacroPoint(date=points[i].date, value=round(yoy, 2)))
    return yoy_points


def build_indicator(series_id: str, name: str, unit: str, history: list[MacroPoint]) -> MacroIndicator:
    if not history:
        raise ValueError(f"Empty history for macro series {series_id}")
    recent = history[-24:]
    latest = recent[-1]
    prev = recent[-2] if len(recent) >= 2 else None
    change = round(latest.value - prev.value, 4) if prev is not None else None
    return MacroIndicator(
        series_id=series_id,
        name=name,
        unit=unit,
        latest_value=latest.value,
        previous_value=prev.value if prev else None,
        change=change,
        date=latest.date,
        history=recent,
    )


class FredMacroProvider(MacroProvider):
    """Fetches US yields, Fed Funds, 2s10s spread, and CPI YoY from public FRED CSV endpoints."""

    name = "fred"
    capabilities = {"macro"}

    def __init__(self, timeout: float = 12.0) -> None:
        self.timeout = timeout

    async def _fetch_series(self, client: httpx.AsyncClient, series_id: str) -> list[MacroPoint]:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        resp = await client.get(url)
        resp.raise_for_status()
        return parse_fred_csv(resp.text)

    async def get_macro(self) -> MacroData:
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            tasks = [self._fetch_series(client, sid) for sid, _, _ in FRED_SERIES]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        series_map: dict[str, list[MacroPoint]] = {}
        for (sid, _, _), result in zip(FRED_SERIES, results):
            if isinstance(result, Exception):
                continue
            if result:
                series_map[sid] = result

        if not series_map:
            raise RuntimeError("All FRED macro CSV fetches failed")

        indicators: list[MacroIndicator] = []
        if "DGS10" in series_map:
            indicators.append(build_indicator("DGS10", "US 10Y Treasury", "%", series_map["DGS10"]))
        if "DGS2" in series_map:
            indicators.append(build_indicator("DGS2", "US 2Y Treasury", "%", series_map["DGS2"]))

        if "DGS10" in series_map and "DGS2" in series_map:
            dgs2_by_date = {p.date: p.value for p in series_map["DGS2"][-120:]}
            spread_hist = [
                MacroPoint(date=p.date, value=round(p.value - dgs2_by_date[p.date], 4))
                for p in series_map["DGS10"][-120:]
                if p.date in dgs2_by_date
            ]
            if spread_hist:
                indicators.append(build_indicator("T10Y2Y", "2s10s Yield Spread", "%", spread_hist))

        if "DFF" in series_map:
            indicators.append(build_indicator("DFF", "Effective Fed Funds", "%", series_map["DFF"]))

        if "CPIAUCSL" in series_map:
            cpi_yoy = compute_cpi_yoy(series_map["CPIAUCSL"])
            if cpi_yoy:
                indicators.append(build_indicator("CPI_YOY", "US CPI YoY", "%", cpi_yoy))

        if not indicators:
            raise RuntimeError("No macro indicators could be built from FRED responses")

        return MacroData(indicators=indicators)
