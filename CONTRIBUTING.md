# Contributing

This repo is a **local Docker showcase**. Changes that keep it runnable with:

```bash
docker compose up -d --build
docker compose exec ollama ollama pull mistral
docker compose exec ollama ollama pull nomic-embed-text
```

…without cloud AI APIs are welcome.

## Checks before a PR

- From **`doc-decision-engine/`**: `docker compose up -d db` then `docker compose run --rm --no-deps app pytest -q` (same pattern as CI).
- Optional: `docker compose build app`.
- Do not commit **`.env`** or runtime files under **`uploads/`** (see **`.gitignore`**; only **`uploads/.gitkeep`** is tracked).

**Git root:** For CI to work as written, the GitHub **repository root** should be this project folder, or update **`.github/workflows/ci.yml`** `working-directory` / paths for a monorepo layout (see **README** “Publishing to GitHub”).

## Style

- Match existing FastAPI / SQLAlchemy patterns; prefer small, focused PRs.
