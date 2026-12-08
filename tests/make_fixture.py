"""生成上传接口测试用的已填写 Excel 模板。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.datasource.upload import generate_template
from openpyxl import load_workbook


def fill(wb, sheet, keyword, value):
    ws = wb[sheet]
    col = next(c.column for c in ws[1] if keyword in str(c.value))
    for row in range(2, 6):
        ws.cell(row=row, column=col, value=value * (row - 1))


if __name__ == "__main__":
    wb = load_workbook(generate_template())
    fill(wb, "利润表", "营业收入", 1e9)
    fill(wb, "利润表", "归母净利润", 2e8)
    fill(wb, "资产负债表", "资产总计", 5e9)
    fill(wb, "资产负债表", "负债合计", 2e9)
    out = Path(__file__).with_name("filled_template.xlsx")
    wb.save(out)
    print("FIXTURE_OK", out)
