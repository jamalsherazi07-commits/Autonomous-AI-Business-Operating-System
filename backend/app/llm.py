"""Optional LLM access over plain HTTP. Returns None when unconfigured or on any failure,
so every caller has a deterministic fallback and the system works with no API key."""
import logging

import httpx

from .config import settings

log = logging.getLogger("bos.llm")


def available() -> bool:
    p = settings.llm_provider
    return (p == "openai" and bool(settings.openai_api_key)) or (p == "gemini" and bool(settings.gemini_api_key))


def complete(system: str, prompt: str, json_mode: bool = False, timeout: float = 30) -> str | None:
    if not available():
        return None
    try:
        if settings.llm_provider == "openai":
            body = {
                "model": settings.openai_model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": 0.2,
            }
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            r = httpx.post(
                f"{settings.openai_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=body,
                timeout=timeout,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.gemini_model}:generateContent"
        )
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        }
        if json_mode:
            body["generationConfig"] = {"responseMimeType": "application/json"}
        r = httpx.post(url, params={"key": settings.gemini_api_key}, json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as exc:  # noqa: BLE001
        log.warning("LLM call failed, falling back to deterministic logic: %s", exc)
        return None
