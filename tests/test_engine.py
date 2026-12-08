"""离线单元测试：不依赖网络，验证比率、红旗、模板与上传解析。"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.datasource.upload import generate_template, parse_upload
from backend.engine.ratios import compute_ratios
from backend.engine.redflags import detect_redflags
from backend.engine.report import build_report
from backend.models import CompanyData, empty_period


def sample_periods():
    rows = []
    for i, year in enumerate([2022, 2023, 2024, 2025]):
        p = empty_period(f"{year}-12-31")
        p.update({
            "revenue": 1e10 * (1 + 0.1 * i),
            "operating_cost": 6e9 * (1 + 0.1 * i),
            "gross_profit": 4e9 * (1 + 0.1 * i),
            "net_profit": 1e9 * (1 + 0.1 * i),
            "total_assets": 2e10 + i * 1e9,
            "current_assets": 8e9 + i * 4e8,
            "cash": 6e9 + i * 3e8,
            "accounts_receivable": 1e9 * (1 + 0.3 * i),
            "inventory": 8e8,
            "total_liabilities": 1.2e10 + i * 8e8,
            "current_liabilities": 6e9,
            "short_term_debt": 3e9,
            "long_term_debt": 2e9,
            "equity": 8e9 + i * 2e8,
            "total_equity": 8e9 + i * 2e8,
            "goodwill": 4e9,
            "operating_cashflow": 5e8,
            "capex": 4e8,
        })
        rows.append(p)
    return rows


def test_ratios_and_flags():
    periods = sample_periods()
    ratios = compute_ratios(periods)
    assert len(ratios) == 4
    assert abs(ratios[0]["gross_margin"] - 0.4) < 1e-9
    assert ratios[1]["revenue_yoy"] > 0
    assert ratios[-1]["roe"] is not None
    flags = detect_redflags(periods, ratios)
    assert any(f["title"] == "商誉占比偏高" for f in flags)
    assert any(f["title"] == "存贷双高" for f in flags)


def test_report():
    company = CompanyData("测试企业", "TEST", "上传数据", "CNY", "单测", sample_periods())
    report = build_report(company)
    assert report["meta"]["period_count"] == 4
    assert 0 <= (report["overall_score"] or 0) <= 100
    assert len(report["chart"]["periods"]) == 4


def test_template_roundtrip():
    from openpyxl import load_workbook
    buf = generate_template()
    assert buf.getbuffer().nbytes > 3000
    # 空模板只有日期：应因缺乏财务科目被拒绝
    try:
        parse_upload(buf.getvalue())
        raise AssertionError("空模板应被拒绝")
    except ValueError:
        pass

    # 填入最小数据集后应能正常解析
    wb = load_workbook(buf)
    def fill(sheet, keyword, value):
        ws = wb[sheet]
        col = next(c.column for c in ws[1] if keyword in str(c.value))
        for row in range(2, 6):
            ws.cell(row=row, column=col, value=value * (row - 1))
    fill("利润表", "营业收入", 1e9)
    fill("利润表", "归母净利润", 2e8)
    fill("资产负债表", "资产总计", 5e9)
    fill("资产负债表", "负债合计", 2e9)
    out = io.BytesIO(); wb.save(out); out.seek(0)
    company = parse_upload(out.getvalue(), company_name="模板测试")
    assert company.periods[0]["period"] == "2022-12-31"
    assert company.periods[-1]["revenue"] == 4e9


if __name__ == "__main__":
    test_ratios_and_flags()
    test_report()
    test_template_roundtrip()
    print("ALL_TESTS_PASSED")
