import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.router import router
from .database.engine import get_engine, dispose_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)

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


@app.get("/")
async def root():
    return {"service": "AskBI", "version": "0.1.0", "status": "ok"}


@app.on_event("startup")
def startup():
    get_engine()


@app.on_event("shutdown")
def shutdown():
    dispose_engine()
