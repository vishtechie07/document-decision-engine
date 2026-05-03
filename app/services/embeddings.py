import httpx

from app.config import settings


def _embedding_http_error(exc: Exception, endpoint: str) -> str:
    if isinstance(exc, httpx.ConnectError):
        return (
            "Cannot reach Ollama. Ensure the ollama service is running and models "
            f"are pulled (e.g. {settings.embedding_model}). "
            f"Tried: {settings.ollama_base_url}{endpoint}"
        )
    if isinstance(exc, httpx.HTTPStatusError):
        body = (exc.response.text or "")[:500]
        return (
            f"Ollama returned {exc.response.status_code} for {endpoint}. {body}"
        )
    return f"Ollama embedding request failed: {exc}"


def _embedding_from_json(data: dict) -> list[float]:
    embeds = data.get("embeddings")
    if embeds:
        vec = embeds[0]
        if not vec:
            raise RuntimeError("Ollama returned empty embedding")
        return list(vec)
    vec = data.get("embedding")
    if vec:
        return list(vec)
    raise RuntimeError("Ollama response missing embedding vectors")


async def generate_embedding(text: str) -> list[float]:
    text = (text or "").strip()
    if not text:
        raise ValueError("Cannot embed empty text")

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            r = await client.post(
                f"{settings.ollama_base_url}/api/embed",
                json={"model": settings.embedding_model, "input": text},
            )
        except httpx.RequestError as e:
            raise RuntimeError(_embedding_http_error(e, "/api/embed")) from e

        if r.status_code == 404:
            try:
                r = await client.post(
                    f"{settings.ollama_base_url}/api/embeddings",
                    json={"model": settings.embedding_model, "prompt": text},
                )
            except httpx.RequestError as e:
                raise RuntimeError(
                    _embedding_http_error(e, "/api/embeddings")
                ) from e
            try:
                r.raise_for_status()
            except httpx.HTTPStatusError as e:
                raise RuntimeError(
                    _embedding_http_error(e, "/api/embeddings")
                ) from e
            return _embedding_from_json(r.json())
        try:
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(_embedding_http_error(e, "/api/embed")) from e
        return _embedding_from_json(r.json())


async def generate_embeddings_batch(texts: list[str]) -> list[list[float]]:
    cleaned = []
    for t in texts:
        s = (t or "").strip()
        if not s:
            raise ValueError("Cannot embed empty chunk; check document extraction")
        cleaned.append(s)

    async with httpx.AsyncClient(timeout=300.0) as client:
        try:
            r = await client.post(
                f"{settings.ollama_base_url}/api/embed",
                json={"model": settings.embedding_model, "input": cleaned},
            )
        except httpx.RequestError as e:
            raise RuntimeError(_embedding_http_error(e, "/api/embed")) from e

        if r.status_code == 404:
            out = []
            for s in cleaned:
                out.append(await generate_embedding(s))
            return out

        try:
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(_embedding_http_error(e, "/api/embed")) from e

        data = r.json()
        vecs = data.get("embeddings") or []
        if len(vecs) != len(cleaned):
            raise RuntimeError(
                "Ollama batch embed length mismatch "
                f"(expected {len(cleaned)}, got {len(vecs)})"
            )
        return [list(v) for v in vecs]
