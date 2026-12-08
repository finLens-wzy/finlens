"""红旗检测：可解释的会计异常规则库。

每条规则输出：名称、严重度、期间、触发依据、核查建议。
规则刻意保持透明，不使用黑箱模型——这是本作品可以深挖讲解的设计选择。
"""
from typing import Optional


def _pct(x: Optional[float]) -> str:
    return "数据不足" if x is None else f"{x * 100:.1f}%"


def _num(x: Optional[float]) -> str:
    return "数据不足" if x is None else f"{x:.2f}"


def detect_redflags(periods: list[dict], ratios: list[dict]) -> list[dict]:
    flags: list[dict] = []

    def add(title, severity, period, detail, suggestion):
        flags.append({
            "title": title, "severity": severity, "period": period,
            "detail": detail, "suggestion": suggestion,
        })

    for idx, (p, r) in enumerate(zip(periods, ratios)):
        period = p.get("period", "")
        assets, cash = p.get("total_assets"), p.get("cash")
        debt = (p.get("short_term_debt") or 0) + (p.get("long_term_debt") or 0)

        # 1. 存贷双高
        if assets and cash is not None and debt > 0:
            cash_ratio, debt_ratio = cash / assets, debt / assets
            if cash_ratio > 0.25 and debt_ratio > 0.20:
                add("存贷双高", "high", period,
                    f"货币资金占总资产 {_pct(cash_ratio)}，有息负债占 {_pct(debt_ratio)}。",
                    "核查受限资金、资金归集安排及借款用途，确认存款真实性与资金成本。")

        # 2/3. 应收与存货增速显著超过收入
        for field, label, rule_name in [
            ("accounts_receivable", "应收账款", "应收增速异常"),
            ("inventory", "存货", "存货增速异常"),
        ]:
            item_yoy = None
            if idx > 0 and field in p and field in periods[idx - 1]:
                prev = periods[idx - 1]
                if p[field] is not None and prev[field] not in (None, 0):
                    item_yoy = (p[field] - prev[field]) / abs(prev[field])
            rev_yoy, net_yoy = r.get("revenue_yoy"), r.get("profit_yoy")
            if item_yoy is not None and (rev_yoy is not None or net_yoy is not None):
                benchmark = rev_yoy if rev_yoy is not None else net_yoy
                if item_yoy > 0.20 and item_yoy - benchmark > 0.20:
                    add(rule_name, "medium", period,
                        f"{label}同比增长 {_pct(item_yoy)}，营收同比 {_pct(benchmark)}，差距超过 20 个百分点。",
                        f"核查{label}账龄结构、客户集中度及收入确认时点，关注放宽信用政策催收收入的可能。")

        # 4. 利润与现金流连续背离
        if r.get("ocf_to_profit") is not None and r["ocf_to_profit"] < 0.5:
            same_run = 0
            for other in ratios:
                if other.get("ocf_to_profit") is not None and other["ocf_to_profit"] < 0.5:
                    same_run += 1
            if same_run >= 2 and (p.get("net_profit") or 0) > 0:
                add("净利润现金含量偏低", "high", period,
                    f"经营现金流/归母净利润仅 {_num(r['ocf_to_profit'])}，且已有 {same_run} 期低于 0.5。",
                    "核查应收账款回款、收入质量及关联交易，关注利润确认与现金回收的时间差。")

        # 5. 商誉占比过高
        if assets and p.get("goodwill"):
            ratio = p["goodwill"] / assets
            if ratio > 0.15:
                add("商誉占比偏高", "medium", period,
                    f"商誉占总资产 {_pct(ratio)}。",
                    "关注被收购资产业绩承诺完成情况与未来减值测试假设。")

        # 6. 毛利率大幅波动
        if r.get("gross_margin") is not None:
            if idx > 0 and ratios[idx - 1].get("gross_margin") is not None:
                delta = r["gross_margin"] - ratios[idx - 1]["gross_margin"]
                if abs(delta) > 0.10:
                    add("毛利率异常波动", "medium", period,
                        f"毛利率较上期变动 {_pct(delta)} 至 {_pct(r['gross_margin'])}。",
                        "核查产品结构、原材料成本与会计政策变更，判断波动是否可持续。")

        # 7. 杠杆过高
        if r.get("debt_ratio") is not None and r["debt_ratio"] > 0.70:
            add("资产负债率偏高", "high" if r["debt_ratio"] > 0.80 else "medium", period,
                f"资产负债率 {_pct(r['debt_ratio'])}。",
                "关注债务期限结构、利息保障倍数及再融资安排。")

        # 8. 短期偿债压力
        if r.get("current_ratio") is not None and r["current_ratio"] < 1.0:
            add("流动比率偏低", "medium", period,
                f"流动比率 {_num(r['current_ratio'])}，流动资产不足以覆盖流动负债。",
                "核查短期借款到期分布、经营性现金流及未使用授信额度。")

        # 9. 增收不增现金
        if r.get("revenue_yoy") is not None and r["revenue_yoy"] > 0.15 and p.get("operating_cashflow") is not None:
            if p["operating_cashflow"] < 0:
                add("增收不增现金", "high", period,
                    f"营收同比增长 {_pct(r['revenue_yoy'])}，但经营现金流为净流出。",
                    "核查销售回款政策、存货备货节奏及是否存在渠道压货。")

    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(flags, key=lambda x: (order.get(x["severity"], 3), x["period"]))
