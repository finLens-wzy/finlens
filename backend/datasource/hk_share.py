"""港股数据源：东方财富港股财报（akshare 封装），长表转宽表后归一化。"""
import io
import re
import sys

import akshare as ak
import pandas as pd

from ..models import CompanyData, empty_period

# 港股项目名称 -> 标准字段。港股报表科目名称由数据商决定，缺失项自动降级为 None。
ITEM_MAP = {
    "总资产": "total_assets",
    "流动资产合计": "current_assets",
    "现金及等价物": "cash",
    "应收帐款": "accounts_receivable",
    "存货": "inventory",
    "总负债": "total_liabilities",
    "流动负债合计": "current_liabilities",
    "短期贷款": "short_term_debt",
    "长期贷款": "long_term_debt",
    "股东权益": "equity",
    "总权益": "total_equity",
    "营业额": "revenue",
    "毛利": "gross_profit",
    "经营溢利": "operating_profit",
    "股东应占溢利": "net_profit",
    "除税前溢利": "total_profit",
    "税项": "tax",
    "融资成本": "finance_expense",
    "经营业务现金净额": "operating_cashflow",
    "购建固定资产": "capex_fixed",
    "购建无形资产及其他资产": "capex_intangible",
    "投资业务现金净额": "invest_cashflow",
    "融资业务现金净额": "finance_cashflow",
}


def normalize_hk_code(code: str) -> str:
    digits = re.sub(r"\D", "", code.strip().upper())
    if not 1 <= len(digits) <= 5:
        raise ValueError(f"港股代码应为1-5位数字，收到：{code}")
    return digits.zfill(5)


def _fetch_table(symbol: str, indicator: str) -> pd.DataFrame:
    with io.StringIO() as sink:
        old_stderr = sys.stderr
        sys.stderr = sink
        try:
            return ak.stock_financial_hk_report_em(
                symbol=symbol, indicator=indicator, period="年度"
            )
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"拉取港股{indicator}失败：{exc}") from exc
        finally:
            sys.stderr = old_stderr


def _pivot(df: pd.DataFrame, dates: list[str]) -> dict[str, list]:
    """长表 -> {标准字段: [按 dates 顺序排列的值]}。"""
    df = df.copy()
    # 三张表的列结构略有差异：统一使用每张表都有的「报告期」列
    df["_date"] = pd.to_datetime(df["报告期"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df[df["_date"].isin(dates)]
    df = df.drop_duplicates(subset=["_date", "项目名称"], keep="first")
    out: dict[str, list] = {}
    for item, field in ITEM_MAP.items():
        sub = df[df["项目名称"] == item].set_index("_date")["金额"]
        out[field] = [float(sub[d]) if d in sub.index and pd.notna(sub[d]) else None for d in dates]
    return out


def fetch_hk_share(code: str, periods: int = 8) -> CompanyData:
    symbol = normalize_hk_code(code)
    bs = _fetch_table(symbol, "资产负债表")
    pl = _fetch_table(symbol, "利润表")
    cf = _fetch_table(symbol, "现金流量表")

    dates = sorted(
        pd.to_datetime(bs["报告期"], errors="coerce").dt.strftime("%Y-%m-%d").dropna().unique().tolist(),
        reverse=True,
    )[:periods]
    if not dates:
        raise RuntimeError("未获取到港股年度报告数据，请检查代码是否正确")

    name = "港股上市公司"
    if "股票简称" in bs.columns and not bs.empty:
        name = str(bs.iloc[0]["股票简称"])

    b, p, c = _pivot(bs, dates), _pivot(pl, dates), _pivot(cf, dates)
    rows = []
    for i, date in enumerate(dates):
        row = empty_period(date)
        for source in (b, p, c):
            for field, values in source.items():
                if values[i] is not None:
                    row[field] = values[i]
        capex = row.pop("capex_fixed", None)
        capex_int = row.pop("capex_intangible", None)
        parts = [v for v in (capex, capex_int) if v is not None]
        row["capex"] = sum(abs(v) for v in parts) if parts else None
        if row["gross_profit"] is None and row["revenue"] is not None and row["operating_cost"] is not None:
            row["gross_profit"] = row["revenue"] - row["operating_cost"]
        rows.append(row)

    return CompanyData(
        name=name, code=symbol + ".HK", market="港股", currency="报告币种",
        source="东方财富港股财报（akshare 接口）· 年度报告", periods=list(reversed(rows)),
    )
