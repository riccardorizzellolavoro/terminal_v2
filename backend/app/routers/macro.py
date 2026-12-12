"""Global Macro benchmarks (TradingView yields/FX/commodities) + FRED macro series."""

import asyncio
from fastapi import APIRouter, Query, Request

from app.models.common import ApiResponse
from app.models.macro import MacroBenchmark, MacroData


GLOBAL_MACRO_BENCHMARKS = [
    ("TVC:US10Y", "US 10Y Treasury Yield", "BOND", "%"),
    ("TVC:US02Y", "US 2Y Treasury Yield", "BOND", "%"),
    ("TVC:DE10Y", "Germany 10Y Bund Yield", "BOND", "%"),
    ("TVC:IT10Y", "Italy 10Y BTP Yield", "BOND", "%"),
    ("TVC:JP10Y", "Japan 10Y JGB Yield", "BOND", "%"),
    ("TVC:DXY", "US Dollar Index (DXY)", "INDEX", ""),
    ("COMEX:GC1!", "Gold Futures (COMEX)", "FUTURES", "USD"),
    ("NYMEX:CL1!", "WTI Crude Oil (NYMEX)", "FUTURES", "USD"),
]

router = APIRouter(prefix="/api/macro", tags=["macro"])


@router.get("", response_model=ApiResponse[MacroData])
async def get_macro_summary(
    request: Request,
    refresh: bool = Query(default=False),
) -> ApiResponse[MacroData]:
    cache = request.app.state.cache
    registry = request.app.state.registry
    settings = request.app.state.settings
    fred_provider = registry.get_macro_provider()
    scanner = registry.get_scanner_provider()

    async def _fetch() -> tuple[dict, str]:
        fred_task = fred_provider.get_macro()
        tv_task = (
            scanner.get_symbols_snapshot([sym for sym, _, _, _ in GLOBAL_MACRO_BENCHMARKS])
            if scanner is not None
            else asyncio.sleep(0, result={})
        )
        fred_res, tv_res = await asyncio.gather(fred_task, tv_task, return_exceptions=True)

        indicators = []
        used_providers: list[str] = []

        if not isinstance(fred_res, Exception):
            indicators = [ind.model_dump() for ind in fred_res.indicators]
            used_providers.append(fred_provider.name)

        benchmarks: list[dict] = []
        if not isinstance(tv_res, Exception) and isinstance(tv_res, dict) and tv_res:
            for tv_sym, name, cat, unit in GLOBAL_MACRO_BENCHMARKS:
                snap = tv_res.get(tv_sym)
                if snap:
                    benchmarks.append(
                        MacroBenchmark(
                            tv_symbol=tv_sym,
                            name=name,
                            category=cat,
                            unit=unit,
                            price=snap["price"],
                            change_abs=snap["change_abs"],
                            change_pct=snap["change_pct"],
                            rsi=snap["rsi"],
                            rating_label=snap["rating_label"],
                        ).model_dump()
                    )
            if benchmarks and scanner is not None:
                used_providers.append(scanner.name)

        if not indicators and not benchmarks:
            raise RuntimeError("Both TradingView macro benchmarks and FRED endpoints failed")

        return (
            {"benchmarks": benchmarks, "indicators": indicators},
            "+".join(dict.fromkeys(used_providers)) or "fred",
        )

    payload, meta = await cache.get_or_fetch(
        cache_key="macro:summary:v2",
        category="macro",
        provider_name="tradingview+fred",
        fetcher=_fetch,
        ttl_seconds=settings.ttls.get("macro", 300),
        force_refresh=refresh,
    )
    return ApiResponse[MacroData](data=MacroData(**payload), meta=meta)
