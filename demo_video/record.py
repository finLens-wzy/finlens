"""录制 FinLens 演示视频（raw webm）。

用系统 Edge + Playwright 录制真实页面交互；分析接口用本地 fixture 拦截，
画面展示真实数据但不受录制时网络波动影响。字幕以页面内浮层实现，随录制一同录入。
"""
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
FIX = HERE / "fixtures"
RAW = HERE / "raw"
RAW.mkdir(exist_ok=True)


def _find_browser() -> str | None:
    """跨平台查找 Edge/Chrome，找不到则回退到 Playwright 自带 Chromium。"""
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
    return None  # 交给 Playwright 自带浏览器


EDGE = _find_browser()
URL = "http://127.0.0.1:8000"


def load(name: str) -> str:
    return (FIX / f"{name}.json").read_text(encoding="utf-8")


def inject_overlays(page):
    page.evaluate("""() => {
      // 背景浅蓝增强：原 CSS --bg=#f6f8fb 太浅，视频里观感发白
      const bg = document.createElement('style');
      bg.textContent = ':root{--bg:#e9f1fb!important}body{background:#e9f1fb!important}.hero-points span{background:#fff!important;border:1px solid #dbe6f5}.tabs{background:#dfe9f8!important}';
      document.head.appendChild(bg);
      const cap = document.createElement('div'); cap.id = '__cap';
      cap.style.cssText = 'position:fixed;left:50%;bottom:40px;transform:translateX(-50%);white-space:nowrap;max-width:94%;background:rgba(15,23,42,.62);color:#fff;font:600 21px/1.35 "Segoe UI",Arial,sans-serif;padding:6px 16px;border-radius:6px;z-index:99999;text-align:center;opacity:0;transition:opacity .3s ease;pointer-events:none;letter-spacing:.2px;text-shadow:0 1px 2px rgba(0,0,0,.4);';
      document.body.appendChild(cap);
      const intro = document.createElement('div'); intro.id = '__intro';
      intro.style.cssText = 'position:fixed;inset:0;background:#0f172a;z-index:99998;opacity:1;transition:opacity .6s ease;pointer-events:none;';
      document.body.appendChild(intro);
    }""")


def caption(page, text, hold):
    page.evaluate("""(t) => {
      const el = document.getElementById('__cap'); el.style.opacity = '0';
      setTimeout(() => { el.textContent = t; el.style.opacity = '1'; }, 340);
    }""", text)
    page.wait_for_timeout(hold)


def fade_out_intro(page):
    page.evaluate("document.getElementById('__intro').style.opacity = '0'")
    page.wait_for_timeout(700)


def smooth_scroll(page, total, steps=20, dt=150):
    for _ in range(steps):
        page.mouse.wheel(0, total / steps)
        page.wait_for_timeout(dt)


def main():
    with sync_playwright() as p:
        launch_kw = dict(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=1"],
        )
        if EDGE:
            launch_kw["executable_path"] = EDGE
        browser = p.chromium.launch(**launch_kw)
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            record_video_dir=str(RAW),
            record_video_size={"width": 1280, "height": 800},
        )
        page = ctx.new_page()
        page.goto(URL, wait_until="networkidle", timeout=30000)
        inject_overlays(page)

        def h_stock(route):
            body = route.request.post_data_json or {}
            data = load("tencent") if body.get("market") == "港股" else load("maotai")
            route.fulfill(status=200, content_type="application/json", body=data)

        def h_upload(route):
            route.fulfill(status=200, content_type="application/json", body=load("upload"))

        page.route("**/api/analyze/stock", h_stock)
        page.route("**/api/analyze/upload", h_upload)
        video = page.video

        # 片头
        fade_out_intro(page)
        caption(page, "FinLens - One Engine, Two Entry Points", 4800)

        # 入口一：股票代码
        caption(page, "Entry 1: Enter a stock code to pull multi-year financial reports", 3600)
        page.locator("#stock-code").press_sequentially("600519", delay=150)
        page.wait_for_timeout(700)
        page.click("#stock-submit")
        page.wait_for_timeout(900)

        page.wait_for_selector("#report-section:not(.hidden)", timeout=15000)
        page.wait_for_timeout(1200)
        caption(page, "Rule engine: 17 ratios, DuPont analysis, 5-dimension scoring", 4600)

        # 滚动展示图表与红旗
        caption(page, "9 accounting red flags: cash-debt, receivables surge, profit-cash gap", 3000)
        smooth_scroll(page, 480, 20, 150)
        page.wait_for_timeout(900)
        smooth_scroll(page, 420, 18, 150)
        page.wait_for_timeout(700)
        smooth_scroll(page, 380, 16, 150)
        caption(page, "Each flag comes with verification guidance - explainable and reviewable", 4200)

        # 港股
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(700)
        page.click("button.seg[data-market='港股']")
        page.locator("#stock-code").fill("")
        page.locator("#stock-code").press_sequentially("00700", delay=160)
        caption(page, "Same engine, now with Hong Kong filings", 3200)
        page.click("#stock-submit")
        page.wait_for_function(
            "document.getElementById('report-meta').textContent.includes('00700')",
            timeout=15000,
        )
        page.wait_for_timeout(800)
        page.evaluate("document.getElementById('report-section').scrollIntoView()")
        caption(page, "Tencent Holdings - 8 periods, overall score 76.6", 4000)

        # 入口二：上传报表
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(600)
        page.click("button.tab[data-tab='upload']")
        caption(page, "Entry 2: Upload statement templates for PE/VC and private firms", 4400)
        page.hover("a.template-link")
        page.wait_for_timeout(1200)

        # 结尾
        page.evaluate("window.scrollTo(0,0)")
        caption(page, "FinLens - Explainable, rule-based, local research tool only", 5400)

        raw_path = video.path()
        ctx.close()
        browser.close()
        print("RAW_PATH:", raw_path, flush=True)


if __name__ == "__main__":
    main()
