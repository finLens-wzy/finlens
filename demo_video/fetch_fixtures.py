"""从本地 FinLens API 拉取真实分析结果，存为录制用 fixture。

录制时用 Playwright 拦截 /api/analyze/* 请求返回这些 JSON，
使画面展示真实数据，但不依赖录制时的实时网络。
"""
import json
import sys
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000"
HERE = Path(__file__).parent
FIX = HERE / "fixtures"
FIX.mkdir(exist_ok=True)


def fetch(name, payload):
    print(f"[fetch] {name} ...", flush=True)
    r = requests.post(f"{BASE}/api/analyze/stock", json=payload, timeout=180)
    r.raise_for_status()
    data = r.json()
    (FIX / f"{name}.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )
    m = data["meta"]
    print(
        f"  ok: {m['name']} {m['code']} periods={m['period_count']} "
        f"score={data['overall_score']} flags={len(data['redflags'])}",
        flush=True,
    )
    return data


if __name__ == "__main__":
    # A股：贵州茅台 —— 股票代码入口主演示
    fetch("maotai", {"code": "600519", "market": "A股", "periods": 8})
    # 港股：腾讯控股 —— 展示代码入口支持港股
    try:
        fetch("tencent", {"code": "00700", "market": "港股", "periods": 8})
    except Exception as exc:  # 港股接口偶发失败则跳过，不影响主演示
        print(f"  [warn] 港股抓取失败，将只用A股: {exc}", flush=True)
    print("DONE", flush=True)
