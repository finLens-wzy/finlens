"""一条命令启动：python run.py 然后访问 http://127.0.0.1:8000"""
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    print("\n  FinLens 启动中... 浏览器打开 http://127.0.0.1:8000\n")
    uvicorn.run("backend.app:app", host="127.0.0.1", port=8000, reload=False, log_level="info")
