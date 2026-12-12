"""Company fundamentals and financial statement schemas."""

from pydantic import BaseModel


class FinancialPeriodRow(BaseModel):
    """Single fiscal period row for the financial summary table."""

    period: str
    revenue: float | None = None
    gross_profit: float | None = None
    operating_income: float | None = None
    net_income: float | None = None
    eps: float | None = None


class FundamentalsData(BaseModel):
    """Key valuation multiples, profitability stats, and recent financials."""

    symbol: str
    name: str | None = None
    sector: str | None = None
    industry: str | None = None
    currency: str = "USD"
    market_cap: float | None = None
    pe_trailing: float | None = None
    pe_forward: float | None = None
    peg_ratio: float | None = None
    pb_ratio: float | None = None
    ev_ebitda: float | None = None
    profit_margin: float | None = None
    roe: float | None = None
    debt_to_equity: float | None = None
    dividend_yield: float | None = None
    revenue_ttm: float | None = None
    net_income_ttm: float | None = None
    eps_ttm: float | None = None
    week52_high: float | None = None
    week52_low: float | None = None
    financials: list[FinancialPeriodRow] = []
