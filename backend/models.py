"""统一数据模型：不同数据源最终都归一化为 CompanyData。"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CompanyData:
    """一家公司跨越若干期的标准化财务数据。

    所有金额字段单位为「报告币种」，A股为人民币元，港股以年报披露币种为准。
    字段缺失时为 None，分析引擎必须对 None 做降级处理。
    """
    name: str
    code: str
    market: str                 # A股 / 港股 / 上传数据
    currency: str               # CNY / HKD / 用户指定
    source: str                 # 数据源说明，展示在报告页脚
    periods: list[dict] = field(default_factory=list)

    def latest(self) -> dict:
        return self.periods[-1] if self.periods else {}


CANONICAL_FIELDS = [
    "period", "revenue", "operating_cost", "gross_profit", "operating_profit",
    "net_profit", "total_profit", "finance_expense", "tax",
    "total_assets", "current_assets", "cash", "accounts_receivable", "inventory",
    "total_liabilities", "current_liabilities", "short_term_debt", "long_term_debt",
    "equity", "total_equity", "goodwill", "operating_cashflow", "capex",
    "invest_cashflow", "finance_cashflow",
]


def empty_period(period: str) -> dict:
    row: dict[str, Optional[float]] = {k: None for k in CANONICAL_FIELDS}
    row["period"] = period
    return row
