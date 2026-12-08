"""冒烟测试：验证浏览器可被 Playwright 驱动、页面与 ECharts 正常渲染。"""
import json
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
FIX = HERE / "fixtures"


def _find_browser() -> str | None:
    for name in ("msedge", "microsoft-edge", "google-chrome", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    for p in (
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ):
        if os.path.exists(p):
            return p
    return None


EDGE = _find_browser()
URL = "http://127.0.0.1:8000"

# 造一份上传入口 fixture（复用茅台数据，改 meta 模拟一家未上市企业）
maotai = json.loads((FIX / "maotai.json").read_text(encoding="utf-8"))
upload = json.loads(json.dumps(maotai))
upload["meta"]["name"] = "示例制造有限公司"
upload["meta"]["code"] = "UPLOAD-DEMO"
upload["meta"]["market"] = "上传数据"
upload["meta"]["source"] = "用户上传三大报表模板"
(FIX / "upload.json").write_text(
    json.dumps(upload, ensure_ascii=False), encoding="utf-8"
)


def main():
    with sync_playwright() as p:
        launch_kw = dict(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=1"],
        )
        if EDGE:
            launch_kw["executable_path"] = EDGE
        browser = p.chromium.launch(**launch_kw)
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL, wait_until="networkidle", timeout=30000)
        page.screenshot(path=str(HERE / "smoke_home.png"), full_page=True)
        print("home title:", page.title())
        print("has echarts:", page.evaluate("typeof echarts !== 'undefined'"))

        # 拦截分析接口，返回 fixture，验证报告渲染
        def handler(route):
            body = route.request.post_data_json or {}
            if "market" in body and body.get("market") == "港股":
                data = json.loads((FIX / "tencent.json").read_text(encoding="utf-8"))
            else:
                data = json.loads((FIX / "maotai.json").read_text(encoding="utf-8"))
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps(data, ensure_ascii=False))

        page.route("**/api/analyze/stock", handler)
        page.fill("#stock-code", "600519")
        page.click("#stock-submit")
        page.wait_for_selector("#report-section:not(.hidden)", timeout=15000)
        page.wait_for_timeout(1200)
        page.screenshot(path=str(HERE / "smoke_report.png"), full_page=True)
        print("report meta:", page.locator("#report-meta").inner_text())
        print("score:", page.locator("#overall-score").inner_text())
        print("flags:", page.locator("#flag-count").inner_text())
        print("radar canvas:", page.locator("#radar canvas").count())
        print("page errors:", errors[:5])
        browser.close()
        print("SMOKE OK")


if __name__ == "__main__":
    main()
