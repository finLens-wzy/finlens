"""上传模式：标准模板生成 + Excel 解析归一化。"""
import io
from datetime import datetime

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..models import CompanyData, empty_period

# (标准字段, 模板中文列名, 所属报表, 是否必填)
FIELD_SPEC = [
    ("period", "报告期末(YYYY-MM-DD)", "基本信息", True),
    ("revenue", "营业收入/营业额", "利润表", True),
    ("operating_cost", "营业成本", "利润表", False),
    ("gross_profit", "毛利", "利润表", False),
    ("operating_profit", "营业利润/经营溢利", "利润表", False),
    ("net_profit", "归母净利润", "利润表", True),
    ("total_profit", "利润总额/除税前溢利", "利润表", False),
    ("finance_expense", "财务费用/融资成本", "利润表", False),
    ("tax", "所得税费用/税项", "利润表", False),
    ("total_assets", "资产总计", "资产负债表", True),
    ("current_assets", "流动资产合计", "资产负债表", False),
    ("cash", "货币资金/现金及等价物", "资产负债表", False),
    ("accounts_receivable", "应收账款/应收帐款", "资产负债表", False),
    ("inventory", "存货", "资产负债表", False),
    ("total_liabilities", "负债合计", "资产负债表", True),
    ("current_liabilities", "流动负债合计", "资产负债表", False),
    ("short_term_debt", "短期借款", "资产负债表", False),
    ("long_term_debt", "长期借款", "资产负债表", False),
    ("equity", "归母股东权益", "资产负债表", False),
    ("total_equity", "所有者权益合计", "资产负债表", False),
    ("goodwill", "商誉", "资产负债表", False),
    ("operating_cashflow", "经营活动现金流净额", "现金流量表", False),
    ("capex", "购建固定资产等资本开支", "现金流量表", False),
    ("invest_cashflow", "投资活动现金流净额", "现金流量表", False),
    ("finance_cashflow", "筹资活动现金流净额", "现金流量表", False),
]

LABEL_TO_FIELD = {label: field for field, label, _, _ in FIELD_SPEC}
FIELD_TO_LABEL = {field: label for field, label, _, _ in FIELD_SPEC}
SHEETS = ["资产负债表", "利润表", "现金流量表"]


def generate_template() -> io.BytesIO:
    """生成带示例行（仅日期、数值留空）的标准 Excel 模板。"""
    buffer = io.BytesIO()
    wb = pd.ExcelWriter(buffer, engine="openpyxl")
    info = pd.DataFrame({
        "填写说明": [
            "1. 请在三张报表中分别填写至少 2 期数据，至少包含最近两期才可计算同比与趋势。",
            "2. 每期一行，" + FIELD_TO_LABEL["period"] + "格式 YYYY-MM-DD，建议填写年报日期（如 2025-12-31）。",
            "3. 所有金额填写为「报告币种的元」，不要填万元/亿元；亏损用负数表示。",
            "4. 带 * 的字段为必填；其他字段留空时，相关指标会自动降级为「数据不足」。",
            "5. 三张表的期间行必须能按报告期末对齐；未上市公司可只填能拿到的科目。",
            "6. 本工具仅作财务研究与辅助分析，不构成投资建议。",
        ]
    })
    info.to_excel(wb, sheet_name="填写说明", index=False)

    sample_dates = ["2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31"]
    for sheet in SHEETS:
        fields = [f for f, _, s, _ in FIELD_SPEC if s == sheet or f == "period"]
        labels = [(FIELD_TO_LABEL[f] + (" *" if req else "")) for f, _, s, req in FIELD_SPEC if s == sheet or f == "period"]
        data = {lab: sample_dates if f == "period" else [None] * 4 for f, lab in zip(fields, labels)}
        pd.DataFrame(data).to_excel(wb, sheet_name=sheet, index=False)
    wb.close()

    # 用 openpyxl 美化：列宽、表头底色、冻结首行
    from openpyxl import load_workbook
    buffer.seek(0)
    wb2 = load_workbook(buffer)
    header_fill = PatternFill("solid", fgColor="1E3A5F")
    for ws in wb2.worksheets:
        for cell in ws[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.freeze_panes = "A2"
        for col in range(1, ws.max_column + 1):
            ws.column_dimensions[get_column_letter(col)].width = 26
    out = io.BytesIO()
    wb2.save(out)
    out.seek(0)
    return out


def _clean_label(text: str) -> str:
    return str(text).replace("*", "").replace(" ", "").strip()


def _read_sheet(book: pd.ExcelFile, sheet: str) -> pd.DataFrame:
    if sheet not in book.sheet_names:
        return pd.DataFrame()
    df = pd.read_excel(book, sheet_name=sheet)
    df.columns = [_clean_label(c) for c in df.columns]
    return df


def parse_upload(file_bytes: bytes, company_name: str = "上传企业", currency: str = "CNY") -> CompanyData:
    book = pd.ExcelFile(io.BytesIO(file_bytes))
    frames = [_read_sheet(book, s) for s in SHEETS]
    merged: dict[str, dict] = {}

    for df in frames:
        if df.empty or "报告期末(YYYY-MM-DD)" not in df.columns:
            continue
        for _, raw in df.iterrows():
            period = raw["报告期末(YYYY-MM-DD)"]
            if pd.isna(period):
                continue
            if isinstance(period, (pd.Timestamp, datetime)):
                period = period.strftime("%Y-%m-%d")
            period = str(period).strip()[:10]
            row = merged.setdefault(period, empty_period(period))
            for col, value in raw.items():
                field = LABEL_TO_FIELD.get(_clean_label(col))
                if field is None or field == "period" or pd.isna(value):
                    continue
                try:
                    row[field] = float(value)
                except (TypeError, ValueError):
                    continue

    periods = []
    for period in sorted(merged):
        row = merged[period]
        # 忽略只有日期、没有任何财务科目的空行
        if all(v is None for k, v in row.items() if k != "period"):
            continue
        if row["gross_profit"] is None and row["revenue"] is not None and row["operating_cost"] is not None:
            row["gross_profit"] = row["revenue"] - row["operating_cost"]
        periods.append(row)

    if len(periods) < 2:
        raise ValueError("至少需要 2 期包含财务科目的数据才能生成分析报告，请按模板填写后重试")

    return CompanyData(
        name=company_name or "上传企业", code="UPLOAD", market="上传数据",
        currency=currency, source="用户上传的标准模板 Excel", periods=periods,
    )
