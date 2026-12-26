"""Client for the self-hosted Vane search API."""

from time import monotonic
from uuid import UUID

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
_models: dict[tuple[str, str, str], tuple[float, dict, dict]] = {}


def select_model(providers: list, category: str, preferred: str) -> dict:
    for provider in providers:
        for model in provider.get(category, []):
            key = model["key"]
            if preferred and key.removeprefix("models/") == preferred.removeprefix("models/"):
                return {"providerId": provider["id"], "key": key}
    raise ValueError(f"Vane has no configured model matching {category}")


async def select_embedding(client: httpx.AsyncClient, providers: list, preferred: str) -> dict:
    try:
        return select_model(providers, "embeddingModels", preferred)
    except ValueError:
        if preferred.removeprefix("models/") != "gemini-embedding-001":
            raise
        gemini = next((provider for provider in providers if provider["name"].lower() == "gemini"), None)
        if gemini is None:
            raise
    # Vane currently reads the first Gemini model-list page, which can omit embeddings.
    provider_id = str(UUID(gemini["id"]))
    model = "models/gemini-embedding-001"
    response = await client.post(f"/api/providers/{provider_id}/models", json={
        "type": "embedding", "key": model, "name": "Gemini Embedding 001",
    })
    response.raise_for_status()
    return {"providerId": provider_id, "key": model}


def response_sources(data: dict) -> list[dict]:
    sources = []
    rows = data.get("sources") or []
    for row in rows[:30]:
        if not isinstance(row, dict):
            continue
        metadata = row.get("metadata") or {}
        if not isinstance(metadata, dict):
            metadata = {}
        url = metadata.get("url")
        if not isinstance(url, str) or not url.strip():
            continue
        sources.append({
            "url": url,
            "title": str(metadata.get("title") or ""),
            "snippet": str(row.get("content") or ""),
        })
    return sources


async def vane_search(prompt: str, *, query: str = "") -> tuple[str, list[dict]] | None:
    settings = get_settings()
    base = settings.VANE_BASE_URL.strip().rstrip("/")
    if not base:
        return None
    key = (base, settings.VANE_CHAT_MODEL, settings.VANE_EMBEDDING_MODEL)
    try:
        async with httpx.AsyncClient(
            base_url=base, timeout=httpx.Timeout(settings.VANE_TIMEOUT_SECONDS, connect=4),
            follow_redirects=False,
        ) as client:
            if query:
                response = await client.post("/api/evidence", json={"query": query})
                if response.status_code != 404:
                    response.raise_for_status()
                    return "", response_sources(response.json())
            models = _models.get(key)
            if models is None or models[0] <= monotonic():
                provider_response = await client.get("/api/providers")
                provider_response.raise_for_status()
                providers = provider_response.json()["providers"]
                models = (
                    monotonic() + 300,
                    select_model(providers, "chatModels", settings.VANE_CHAT_MODEL),
                    await select_embedding(client, providers, settings.VANE_EMBEDDING_MODEL),
                )
                _models[key] = models
            response = await client.post("/api/search", json={
                "chatModel": models[1],
                "embeddingModel": models[2],
                "optimizationMode": "speed",
                "sources": ["web"],
                "query": prompt,
                "history": [],
                "systemInstructions": (
                    "For this quiz, return the requested JSON object only. Cite directly relevant "
                    "search results by one-based citation numbers in your explanation using [1]."
                ),
                "stream": False,
            })
            response.raise_for_status()
            data = response.json()
            return data.get("message") or "", response_sources(data)
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as exc:
        _models.pop(key, None)
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
        logger.warning("Vane search failed (%s)", status)
        return None
