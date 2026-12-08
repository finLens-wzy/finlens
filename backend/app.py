"""FinLens 后端：FastAPI 提供分析接口并托管前端静态页面。"""
import io
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .datasource.a_share import fetch_a_share, normalize_symbol
from .datasource.hk_share import fetch_hk_share, normalize_hk_code
from .datasource.upload import generate_template, parse_upload
from .engine.report import build_report

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

app = FastAPI(title="FinLens 财报分析引擎", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

# 简单内存缓存：同一标的 10 分钟内不重复拉取公开接口
_CACHE: dict[tuple, tuple[float, dict]] = {}
_TTL = 600


class StockRequest(BaseModel):
    code: str
    market: str = "A股"          # A股 / 港股
    periods: int = 8


def _cached(key: tuple, producer):
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    value = producer()
    _CACHE[key] = (time.time(), value)
    return value


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "FinLens"}


@app.get("/api/template")
def download_template():
    buf = generate_template()
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="FinLens_template.xlsx"'},
    )


@app.post("/api/analyze/stock")
def analyze_stock(req: StockRequest):
    market = req.market.strip()
    periods = max(2, min(req.periods, 12))
    try:
        if market == "港股":
            key = ("HK", normalize_hk_code(req.code), periods)
            company = _cached(key, lambda: fetch_hk_share(req.code, periods))
        elif market == "A股":
            key = ("A", normalize_symbol(req.code), periods)
            company = _cached(key, lambda: fetch_a_share(req.code, periods))
        else:
            raise ValueError("market 仅支持 A股 / 港股")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - 将上游数据错误友好返回
        raise HTTPException(status_code=502, detail=f"数据获取失败：{exc}") from exc
    return build_report(company)


@app.post("/api/analyze/upload")
async def analyze_upload(
    file: UploadFile = File(...),
    company_name: str = Form("上传企业"),
    currency: str = Form("CNY"),
):
    suffix = (file.filename or "").lower()
    if not suffix.endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx / .xlsm 格式的 Excel 文件")
    try:
        content = await file.read()
        company = parse_upload(content, company_name=company_name, currency=currency)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"Excel 解析失败：{exc}") from exc
    return build_report(company)


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


@app.exception_handler(Exception)
async def unhandled_exception(_, exc):  # pragma: no cover
    return JSONResponse(status_code=500, content={"detail": f"服务器内部错误：{exc}"})
