"""Tests assume PostgreSQL (pgvector): docker exposes db on localhost:5433."""

import os

import pytest
from sqlalchemy import text

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://postgres:postgres@127.0.0.1:5433/docengine",
)
os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

_PG_OK = False
try:
    from app.db.database import engine

    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    _PG_OK = True
except Exception:
    pass


def pytest_collection_modifyitems(items, config):
    if _PG_OK:
        return
    reason = (
        "PostgreSQL not reachable (expected post docker compose up: "
        "localhost:5433)"
    )
    skip = pytest.mark.skip(reason=reason)
    for item in items:
        item.add_marker(skip)
