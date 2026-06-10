"""LLM adapters for the assistant (M7.2): OpenAI + Gemini HTTP adapters and a Null adapter used when
no provider key is configured. Secrets come from settings (env) — never logged or echoed.

All real adapters speak HTTP behind the same ``LlmPort``; ``get_llm_port`` (presentation) picks one
from ``BOQ_LLM_PROVIDER``. The shared ``_post_json`` centralises transport + error mapping so the
key is never leaked in an error message."""

from __future__ import annotations

from typing import Any

import httpx

from boq.application.assistant import AssistantUnavailable, LlmPort


def _llm_unavailable_from_status(exc: httpx.HTTPStatusError) -> AssistantUnavailable:
    """Map an HTTP status to an actionable message — without leaking the key/URL/query string."""
    code = exc.response.status_code
    if code == 429:
        message = "LLM rate limit or quota exceeded (HTTP 429) — check your provider quota."
    elif code in (400, 401, 403):
        message = f"LLM rejected the request (HTTP {code}) — check BOQ_LLM_API_KEY."
    else:
        message = f"LLM request failed with HTTP {code}."
    return AssistantUnavailable(message)


async def _post_json(
    *,
    url: str,
    body: dict[str, Any],
    timeout_seconds: float,
    client: httpx.AsyncClient | None,
    headers: dict[str, str] | None = None,
    params: dict[str, str] | None = None,
) -> dict[str, Any]:
    """POST ``body`` as JSON and return the parsed response, mapping transport/HTTP errors to
    ``AssistantUnavailable``. ``client`` is injectable for tests; else one is created per call."""
    try:
        if client is not None:
            resp = await client.post(url, headers=headers, params=params, json=body)
        else:
            async with httpx.AsyncClient(timeout=timeout_seconds) as owned:
                resp = await owned.post(url, headers=headers, params=params, json=body)
        resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise _llm_unavailable_from_status(exc) from exc
    except httpx.HTTPError as exc:
        raise AssistantUnavailable("LLM request failed (network error).") from exc
    return resp.json()


class NullLlmAdapter(LlmPort):
    """Used when no LLM provider key is set: reports unavailable; ``complete`` always raises."""

    def __init__(self, *, provider: str, model: str) -> None:
        self._provider = provider
        self._model = model

    @property
    def available(self) -> bool:
        return False

    @property
    def provider(self) -> str:
        return self._provider

    @property
    def model(self) -> str:
        return self._model

    async def complete(self, *, system: str, prompt: str) -> str:
        raise AssistantUnavailable("No LLM provider is configured (set BOQ_LLM_API_KEY).")


class OpenAiLlmAdapter(LlmPort):
    """OpenAI Chat Completions (``/v1/chat/completions``) adapter.

    Works with any OpenAI-compatible endpoint by overriding ``base_url`` (e.g. Azure OpenAI, a local
    gateway). Auth is a Bearer header; the key is never placed in the URL or logged."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com",
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client

    @property
    def available(self) -> bool:
        return bool(self._api_key)

    @property
    def provider(self) -> str:
        return "openai"

    @property
    def model(self) -> str:
        return self._model

    def _url(self) -> str:
        return f"{self._base_url}/v1/chat/completions"

    def _body(self, *, system: str, prompt: str) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "max_tokens": 1024,
        }

    @staticmethod
    def _extract_text(data: dict[str, Any]) -> str:
        choices = data.get("choices") or []
        if not choices:
            raise AssistantUnavailable("The model returned no answer.")
        message = choices[0].get("message") or {}
        text = (message.get("content") or "").strip()
        if not text:
            raise AssistantUnavailable("The model returned an empty answer.")
        return text

    async def complete(self, *, system: str, prompt: str) -> str:
        data = await _post_json(
            url=self._url(),
            body=self._body(system=system, prompt=prompt),
            headers={"Authorization": f"Bearer {self._api_key}"},
            timeout_seconds=self._timeout,
            client=self._client,
        )
        return self._extract_text(data)


class GeminiLlmAdapter(LlmPort):
    """Google Gemini (Generative Language API) ``generateContent`` adapter."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://generativelanguage.googleapis.com",
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client  # injectable for tests; otherwise a client is created per call

    @property
    def available(self) -> bool:
        return bool(self._api_key)

    @property
    def provider(self) -> str:
        return "gemini"

    @property
    def model(self) -> str:
        return self._model

    def _url(self) -> str:
        return f"{self._base_url}/v1beta/models/{self._model}:generateContent"

    def _body(self, *, system: str, prompt: str) -> dict[str, Any]:
        return {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1024},
        }

    @staticmethod
    def _extract_text(data: dict[str, Any]) -> str:
        candidates = data.get("candidates") or []
        if not candidates:
            # e.g. blocked by safety filters → promptFeedback, or empty
            raise AssistantUnavailable("The model returned no answer.")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise AssistantUnavailable("The model returned an empty answer.")
        return text

    async def complete(self, *, system: str, prompt: str) -> str:
        # The key goes in the query string per Gemini's API; it is never logged.
        data = await _post_json(
            url=self._url(),
            body=self._body(system=system, prompt=prompt),
            params={"key": self._api_key},
            timeout_seconds=self._timeout,
            client=self._client,
        )
        return self._extract_text(data)
