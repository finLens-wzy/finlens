"""财务比率计算层：纯函数、无副作用，便于单元测试与面试讲解。"""
from typing import Optional


def div(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """安全除法：分母为 0 或数据缺失时返回 None。"""
    if a is None or b is None or b == 0:
        return None
    try:
        result = a / b
        return result if abs(result) < 1e12 else None
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def yoy(cur: Optional[float], prev: Optional[float]) -> Optional[float]:
    if cur is None or prev is None or prev == 0:
        return None
    return (cur - prev) / abs(prev)


def avg(cur: Optional[float], prev: Optional[float]) -> Optional[float]:
    if cur is None:
        return prev
    if prev is None:
        return cur
    return (cur + prev) / 2


def compute_ratios(periods: list[dict]) -> list[dict]:
    """按期返回比率字典，顺序与 periods 一致。"""
    out: list[dict] = []
    for i, p in enumerate(periods):
        prev = periods[i - 1] if i > 0 else {}

        assets = avg(p.get("total_assets"), prev.get("total_assets"))
        equity = avg(p.get("equity"), prev.get("equity"))
        ar = avg(p.get("accounts_receivable"), prev.get("accounts_receivable"))
        inv = avg(p.get("inventory"), prev.get("inventory"))

        revenue = p.get("revenue")
        net_profit = p.get("net_profit")
        ocf = p.get("operating_cashflow")
        capex = p.get("capex")
        finance_expense = p.get("finance_expense")
        operating_profit = p.get("operating_profit")

        gross_margin = div(p.get("gross_profit"), revenue)
        net_margin = div(net_profit, revenue)
        asset_turnover = div(revenue, assets)
        roe = div(net_profit, equity)
        fcf = None if ocf is None or capex is None else ocf - abs(capex)

        row = {
            "period": p.get("period"),
            "revenue_yoy": yoy(revenue, prev.get("revenue")),
            "profit_yoy": yoy(net_profit, prev.get("net_profit")),
            "gross_margin": gross_margin,
            "net_margin": net_margin,
            "roe": roe,
            "roa": div(net_profit, assets),
            "asset_turnover": asset_turnover,
            "equity_multiplier": div(assets, equity),
            "current_ratio": div(p.get("current_assets"), p.get("current_liabilities")),
            "quick_ratio": div(
                None if p.get("current_assets") is None or p.get("inventory") is None
                else p["current_assets"] - p["inventory"],
                p.get("current_liabilities"),
            ),
            "debt_ratio": div(p.get("total_liabilities"), p.get("total_assets")),
            "interest_coverage": (
                div((operating_profit or 0) + (finance_expense or 0), finance_expense)
                if finance_expense not in (None, 0) and operating_profit is not None else None
            ),
            "ar_turnover": div(revenue, ar),
            "inventory_turnover": div(p.get("operating_cost"), inv),
            "ocf_to_profit": div(ocf, net_profit),
            "fcf": fcf,
            "fcf_margin": div(fcf, revenue),
        }
        out.append(row)
    return out
