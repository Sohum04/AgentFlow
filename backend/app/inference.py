"""Provider endpoints and model permissions come only from the server."""

import asyncio
import json
import os
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field

from .providers import Definition, Demo, Probe


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=4000)


class ConfigurationError(ValueError):
    pass


def endpoint(a: Definition) -> str:
    local = a.provider == "ollama"
    prefix = "OLLAMA" if local else "OPENAI"
    models = os.getenv(prefix + "_MODELS", "").split(",")
    base = os.getenv(
        prefix + "_BASE_URL", "http://127.0.0.1:11434" if local else ""
    ).rstrip("/")
    parsed = urlsplit(base)
    if (
        a.model not in models
        or not parsed.hostname
        or parsed.username
        or parsed.query
        or parsed.fragment
        or (
            parsed.scheme != "https"
            and not (
                parsed.scheme == "http"
                and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
            )
        )
    ):
        raise ConfigurationError(
            f"Configure {prefix}_MODELS and a trusted {prefix}_BASE_URL on the server."
        )
    return base + ("/api/chat" if local else "/chat/completions")


async def infer(a: Definition, text: str) -> tuple[str, dict[str, str | int]]:
    if a.provider == "demo":
        output = Demo().run(a, Probe(text=text)).output
        return json.dumps(output, ensure_ascii=False), output
    content = await chat(
        a,
        text,
        Answer.model_json_schema(),
        "Return only a JSON object with a single string field named text.",
    )
    answer = Answer.model_validate_json(content)
    return answer.text, {"text": answer.text}


async def chat(
    a: Definition, text: str, schema: dict[str, object], instruction: str
) -> str:
    local = a.provider == "ollama"
    payload: dict[str, object] = {
        "model": a.model,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": f"Role: {a.role}\n{a.system_prompt}\n{instruction}",
            },
            {"role": "user", "content": text},
        ],
    }
    headers = {}
    if local:
        payload.update(
            format=schema,
            options={"temperature": a.temperature, "num_predict": a.max_tokens},
        )
    else:
        payload.update(
            response_format={"type": "json_object"},
            temperature=a.temperature,
            max_tokens=a.max_tokens,
        )
        if key := os.getenv("OPENAI_API_KEY"):
            headers["Authorization"] = "Bearer " + key
    async with (
        asyncio.timeout(a.timeout_seconds),
        httpx.AsyncClient(timeout=a.timeout_seconds, trust_env=False) as client,
        client.stream("POST", endpoint(a), json=payload, headers=headers) as response,
    ):
        response.raise_for_status()
        raw = bytearray()
        async for chunk in response.aiter_bytes():
            if len(raw) + len(chunk) > 262144:
                raise ValueError("Response too large")
            raw.extend(chunk)
    data = json.loads(raw)
    msg = data["message"] if local else data["choices"][0]["message"]
    content = msg["content"]
    if not isinstance(content, str):
        raise TypeError("Expected structured content")
    return content
