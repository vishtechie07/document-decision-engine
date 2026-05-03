from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.db.database import init_db, engine
from app.api.documents import router as documents_router
from app.api.decisions import router as decisions_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Document Decision Engine",
    description=(
        "Local RAG over uploaded documents: chunk, embed (pgvector), ask or decide "
        "with optional rule checks. Uses Ollama for embeddings and chat."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(documents_router)
app.include_router(decisions_router)


@app.get("/health")
async def health():
    body = {"status": "healthy", "service": "doc-decision-engine", "checks": {}}
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        body["checks"]["database"] = True
    except Exception:
        body["checks"]["database"] = False
        body["status"] = "degraded"
    return body
