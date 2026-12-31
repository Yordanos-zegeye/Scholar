from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes_agent import router as agent_router
from app.api.routes_crawler import router as crawler_router
from app.api.routes_profile import router as profile_router
from app.api.routes_saved import router as saved_router
from app.api.routes_scholarships import router as scholarships_router
from app.config import get_settings
from app.db.init_db import init_db
from app.db.session import engine
from app.llm import provider as llm_provider
from app.llm.gemini import gemini_client
from app.llm.ollama import ollama_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("scholar.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await init_db()
        logger.info("Database initialized successfully.")
    except Exception as exc:
        logger.error("Database init warning: %s", exc)
    yield


settings = get_settings()
app = FastAPI(title="Scholar API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scholarships_router)
app.include_router(profile_router)
app.include_router(saved_router)
app.include_router(crawler_router)
app.include_router(agent_router)


@app.get("/api/health")
async def health() -> dict:
    db_ok = False
    db_err = ""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception as exc:
        db_err = str(exc)

    ollama_info = await ollama_client.health()
    gemini_info = gemini_client.health()
    active = llm_provider.active_provider()
    llm_ok = ollama_info.get("ok", False) if active == "ollama" else (gemini_info["configured"] and ollama_info.get("ok", False))
    return {
        "ok": db_ok and llm_ok,
        "llm_provider": active,
        "database": {"ok": db_ok, "error": db_err} if db_err else {"ok": db_ok},
        "ollama": ollama_info,
        "gemini": gemini_info,
    }
