"""报告组装层：把比率、红旗规则翻译成可读的中文分析报告。"""
from typing import Optional

from ..models import CompanyData
from .ratios import compute_ratios
from .redflags import detect_redflags


def _pct(x: Optional[float], digits: int = 1) -> str:
    return "—" if x is None else f"{x * 100:.{digits}f}%"


def _x(x: Optional[float], digits: int = 2) -> str:
    return "—" if x is None else f"{x:,.{digits}f}"


def _yi(x: Optional[float]) -> str:
    """金额转「亿」，数据不足时显示占位符。"""
    return "—" if x is None else f"{x / 1e8:,.2f}"


def _score(value: Optional[float], bands: list[tuple[float, int]]) -> Optional[int]:
    """分段打分：bands 按指标从高到低排列。"""
    if value is None:
        return None
    for threshold, score in bands:
        if value >= threshold:
            return score
    return bands[-1][1]


def _dimension_scores(r: dict) -> dict[str, Optional[int]]:
    debt = r.get("debt_ratio")
    return {
        "盈利能力": _score(r.get("roe"), [(0.20, 95), (0.15, 85), (0.08, 70), (0.03, 55), (-1e9, 35)]),
        "成长能力": _score(r.get("revenue_yoy"), [(0.30, 95), (0.15, 82), (0.05, 68), (0, 55), (-1e9, 35)]),
        "偿债安全": _score(-debt if debt is not None else None,
                        [(-0.30, 95), (-0.45, 80), (-0.60, 65), (-0.75, 45), (-1e9, 25)]),
        "营运效率": _score(r.get("asset_turnover"), [(1.2, 90), (0.8, 78), (0.5, 62), (0.2, 45), (-1e9, 30)]),
        "现金质量": _score(r.get("ocf_to_profit"), [(1.2, 95), (0.8, 85), (0.5, 65), (0.2, 45), (-1e9, 25)]),
    }


def _build_summary(company: CompanyData, raw: dict, ratio: dict, ratios: list[dict]) -> list[str]:
    period = raw.get("period", "")
    lines = [
        f"截至 {period}，{company.name}营业收入 {_yi(raw.get('revenue'))} 亿（{company.currency}），"
        f"同比增长 {_pct(ratio.get('revenue_yoy'))}；归母净利润 {_yi(raw.get('net_profit'))} 亿，"
        f"同比增长 {_pct(ratio.get('profit_yoy'))}。"
    ]
    if ratio.get("gross_margin") is not None or ratio.get("net_margin") is not None:
        lines.append(
            f"毛利率 {_pct(ratio.get('gross_margin'))}，净利率 {_pct(ratio.get('net_margin'))}，"
            f"ROE {_pct(ratio.get('roe'))}。"
        )
    if ratio.get("roe") is not None and ratio.get("net_margin") is not None and ratio.get("asset_turnover") is not None:
        lines.append(
            f"按杜邦分解，ROE 由净利率 {_pct(ratio['net_margin'])}、"
            f"总资产周转率 {_x(ratio['asset_turnover'])} 次与权益乘数 {_x(ratio.get('equity_multiplier'))} 倍共同驱动。"
        )
    else:
        lines.append("部分科目缺失，杜邦分解与部分比率已降级为「—」，建议补全模板数据后重新分析。")

    up = sum(1 for r in ratios if r.get("revenue_yoy") is not None and r["revenue_yoy"] > 0)
    lines.append(
        f"所分析的 {len(ratios)} 期中，有 {up} 期实现收入正增长；"
        f"最新一期经营现金流/归母净利润为 {_x(ratio.get('ocf_to_profit'))}。"
    )
    return lines


def build_report(company: CompanyData) -> dict:
    ratios = compute_ratios(company.periods)
    flags = detect_redflags(company.periods, ratios)
    raw = company.periods[-1] if company.periods else {}
    ratio = ratios[-1] if ratios else {}

    scores = _dimension_scores(ratio)
    valid = [v for v in scores.values() if v is not None]
    overall = round(sum(valid) / len(valid), 1) if valid else None

    chart = {
        "periods": [p.get("period") for p in company.periods],
        "revenue": [p.get("revenue") for p in company.periods],
        "net_profit": [p.get("net_profit") for p in company.periods],
        "operating_cashflow": [p.get("operating_cashflow") for p in company.periods],
        "gross_margin": [r.get("gross_margin") for r in ratios],
        "net_margin": [r.get("net_margin") for r in ratios],
        "roe": [r.get("roe") for r in ratios],
        "debt_ratio": [r.get("debt_ratio") for r in ratios],
        "ocf_to_profit": [r.get("ocf_to_profit") for r in ratios],
    }

    return {
        "meta": {
            "name": company.name, "code": company.code, "market": company.market,
            "currency": company.currency, "source": company.source,
            "period_count": len(company.periods),
            "latest_period": raw.get("period"),
        },
        "summary": _build_summary(company, raw, ratio, ratios),
        "scores": scores,
        "overall_score": overall,
        "raw_statements": company.periods,
        "ratios": ratios,
        "redflags": flags,
        "chart": chart,
        "disclaimer": "本报告由规则引擎基于所披露财务数据自动生成，仅供财务研究与辅助分析，不构成任何投资建议。",
    }
