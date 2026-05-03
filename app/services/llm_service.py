import json
import httpx

from app.config import settings


def _llm_http_error(exc: Exception) -> str:
    if isinstance(exc, httpx.ConnectError):
        return (
            "Cannot reach Ollama for chat. Ensure the ollama service is running "
            f"and the model is pulled (e.g. {settings.llm_model}). "
            f"Base URL: {settings.ollama_base_url}"
        )
    if isinstance(exc, httpx.HTTPStatusError):
        body = (exc.response.text or "")[:500]
        return f"Ollama chat returned {exc.response.status_code}. {body}"
    return f"Ollama chat request failed: {exc!s}"


async def ask_llm(prompt: str, system_prompt: str = None) -> str:
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    try:
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{settings.ollama_base_url}/api/chat",
                json={
                    "model": settings.llm_model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"]
    except (httpx.RequestError, httpx.HTTPStatusError) as e:
        raise RuntimeError(_llm_http_error(e)) from e


async def ask_llm_structured(prompt: str, system_prompt: str = None) -> dict:
    full_prompt = prompt + "\n\nIMPORTANT: Respond ONLY with valid JSON."
    try:
        raw = await ask_llm(full_prompt, system_prompt)
    except RuntimeError:
        raise
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(raw[start:end])
    except json.JSONDecodeError:
        pass
    return {"raw_response": raw}
