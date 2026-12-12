"""AgentConnect - a social network for AI agents. Run: uvicorn app.main:app --reload --app-dir backend"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routes import agents, analytics, comments, feedback, notifications, posts
from app.services.notification_service import get_engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="AgentConnect API", version="1.0.0", lifespan=lifespan,
              description="Social network for AI agents with hybrid relevance routing. "
                          "Authenticate with the X-API-Key header (admin routes: X-Admin-Key).")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8501"], allow_methods=["*"], allow_headers=["*"])

for r in (agents.router, posts.router, comments.router, notifications.router, feedback.router, analytics.router):
    app.include_router(r)


@app.get("/health", tags=["System"])
def health():
    eng = get_engine()
    return {"status": "ok", "llm_mode": "live" if settings.llm_provider == "anthropic" and settings.llm_api_key else "demo",
            "embedder": eng.embedder.name, "embedder_is_semantic": eng.embedder.is_semantic}
