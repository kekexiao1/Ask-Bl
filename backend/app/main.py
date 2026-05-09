import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api.router import router
from .api.ratelimit import RateLimiter
from .database.engine import get_engine, dispose_engine
from .knowledge.loader import KnowledgeLoader

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)

# ── 审计日志（独立文件） ──────────────────
_log_dir = Path(__file__).resolve().parent.parent / "logs"
_log_dir.mkdir(exist_ok=True)
_audit_handler = logging.FileHandler(str(_log_dir / "audit.log"), encoding="utf-8")
_audit_handler.setFormatter(logging.Formatter(
    "%(asctime)s [%(name)s] %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
))
_audit_logger = logging.getLogger("askbi.audit")
_audit_logger.propagate = False
_audit_logger.addHandler(_audit_handler)
_audit_logger.setLevel(logging.INFO)

# ── 限流器 ──────────────────────────────
_rate_limiter = RateLimiter(max_requests=20, window_seconds=60)


app = FastAPI(
    title="AskBI API",
    version="0.1.0",
    description="自然语言 → SQL → 数据 → 图表",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/query"):
        ip = request.client.host if request.client else "unknown"
        ok, wait = _rate_limiter.check(ip)
        if not ok:
            return JSONResponse(
                status_code=429,
                content={"success": False, "error": f"请求过于频繁，请 {wait} 秒后再试"},
            )
    return await call_next(request)


@app.get("/")
async def root():
    return {"service": "AskBI", "version": "0.1.0", "status": "ok"}


@app.on_event("startup")
def startup():
    get_engine()
    KnowledgeLoader.get_instance().init_vector_index()


@app.on_event("shutdown")
def shutdown():
    dispose_engine()
