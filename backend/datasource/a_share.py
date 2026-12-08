"""A股数据源：东方财富财报接口（经 akshare 封装）。"""
import io
import re
import sys
from datetime import datetime

import akshare as ak
import pandas as pd

from ..models import CompanyData, empty_period


def normalize_symbol(code: str) -> str:
    """600519 / sh600519 / 600519.SH -> SH600519。"""
    raw = code.strip().upper()
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 6:
        raise ValueError(f"股票代码应为6位数字，收到：{code}")
    if digits[0] in "69":
        prefix = "SH"
    elif digits[0] in "023":
        prefix = "SZ"
    elif digits[0] in "48":
        prefix = "BJ"
    else:
        prefix = "SH" if raw.startswith("SH") else "SZ"
    return prefix + digits


def _annual_dates(df: pd.DataFrame) -> list[str]:
    dates = pd.to_datetime(df["REPORT_DATE"], errors="coerce")
    mask = dates.dt.month.eq(12) & dates.dt.day.eq(31)
    return sorted(dates[mask].dt.strftime("%Y-%m-%d").unique().tolist(), reverse=True)


def _value(df: pd.DataFrame, col: str, date: str):
    if col not in df.columns:
        return None
    sub = df.loc[df["_date"] == date, col]
    if sub.empty or pd.isna(sub.iloc[0]):
        return None
    try:
        return float(sub.iloc[0])
    except (TypeError, ValueError):
        return None


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["_date"] = pd.to_datetime(df["REPORT_DATE"], errors="coerce").dt.strftime("%Y-%m-%d")
    return df.drop_duplicates(subset="_date", keep="first")


def fetch_a_share(code: str, periods: int = 8) -> CompanyData:
    symbol = normalize_symbol(code)
    # akshare 的进度条走 stderr，读取数据时静音，避免污染 API 日志
    with io.StringIO() as sink:
        old_stderr = sys.stderr
        sys.stderr = sink
        try:
            bs = _prepare(ak.stock_balance_sheet_by_report_em(symbol=symbol))
            pl = _prepare(ak.stock_profit_sheet_by_report_em(symbol=symbol))
            cf = _prepare(ak.stock_cash_flow_sheet_by_report_em(symbol=symbol))
        except Exception as exc:  # noqa: BLE001 - 网络/接口错误统一向上抛
            raise RuntimeError(f"拉取A股财报失败：{exc}") from exc
        finally:
            sys.stderr = old_stderr

    dates = _annual_dates(bs)[:periods]
    if not dates:
        raise RuntimeError("未获取到年度报告数据，请检查代码是否正确")

    name = "A股上市公司"
    if "SECURITY_NAME_ABBR" in bs.columns and not bs.empty:
        name = str(bs.iloc[0]["SECURITY_NAME_ABBR"])

    rows = []
    for date in dates:
        row = empty_period(date)
        row.update({
            "revenue": _value(pl, "TOTAL_OPERATE_INCOME", date),
            "operating_cost": _value(pl, "OPERATE_COST", date),
            "gross_profit": _value(pl, "TOTAL_OPERATE_PROFIT", date),
            "operating_profit": _value(pl, "OPERATE_PROFIT", date),
            "net_profit": _value(pl, "PARENT_NETPROFIT", date),
            "total_profit": _value(pl, "TOTAL_PROFIT", date),
            "finance_expense": _value(pl, "FINANCE_EXPENSE", date),
            "tax": _value(pl, "INCOME_TAX", date),
            "total_assets": _value(bs, "TOTAL_ASSETS", date),
            "current_assets": _value(bs, "TOTAL_CURRENT_ASSETS", date),
            "cash": _value(bs, "MONETARYFUNDS", date),
            "accounts_receivable": _value(bs, "ACCOUNTS_RECE", date),
            "inventory": _value(bs, "INVENTORY", date),
            "total_liabilities": _value(bs, "TOTAL_LIABILITIES", date),
            "current_liabilities": _value(bs, "TOTAL_CURRENT_LIAB", date),
            "short_term_debt": _value(bs, "SHORT_LOAN", date),
            "long_term_debt": _value(bs, "LONG_LOAN", date),
            "equity": _value(bs, "TOTAL_EQUITY", date),
            "total_equity": _value(bs, "TOTAL_EQUITY", date),
            "goodwill": _value(bs, "GOODWILL", date),
            "operating_cashflow": _value(cf, "NETCASH_OPERATE", date),
            "capex": _value(cf, "CONSTRUCT_LONG_ASSET", date),
            "invest_cashflow": _value(cf, "NETCASH_INVEST", date),
            "finance_cashflow": _value(cf, "NETCASH_FINANCE", date),
        })
        if row["gross_profit"] is None and row["revenue"] is not None and row["operating_cost"] is not None:
            row["gross_profit"] = row["revenue"] - row["operating_cost"]
        rows.append(row)

    return CompanyData(
        name=name, code=symbol, market="A股", currency="CNY",
        source="东方财富财报（akshare 接口）· 年度报告", periods=list(reversed(rows)),
    )
