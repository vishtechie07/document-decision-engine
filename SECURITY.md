# Security notes (local demo)

This stack is intended for **trusted local development**, not public internet exposure without hardening.

**Included constraints**

- API container: **`no-new-privileges`**, **`cap_drop: ALL`**, **`pids_limit`**, **`mem_limit`**, enforced **`max_upload_bytes`** on ingest (see **`app/config.py`**). Image runs as **non-root** (`uid 1000`).
- Infra: **`no-new-privileges`** on Postgres/Ollama; memory caps to reduce host abuse.

**Before exposing ports**

- Put the API behind a reverse proxy with TLS and authentication.
- Rotate Postgres credentials via **`DATABASE_URL`** / Compose env (never ship real secrets in compose files committed to git).
- Prefer running without **`--reload`** in production images.
