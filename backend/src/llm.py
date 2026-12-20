"""LLM access: Claude on Amazon Bedrock first, the Gemini API as the fallback.

call_json raises if neither provider answers; callers then use rules / templates.
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request

import config

log = logging.getLogger(__name__)

_client = None
_bedrock_retry_at = 0.0  # time.monotonic() before which Bedrock is skipped


def _get_client():
    global _client
    if _client is None:
        from anthropic import AnthropicBedrockMantle  # imported lazily: not needed in rules mode

        # With the cooldown below, the worst case per search is one 8s Bedrock call plus
        # two Gemini calls (6s each, plus one quick retry), below Lambda's 29s timeout and API Gateway's 30s limit.
        _client = AnthropicBedrockMantle(
            aws_region=config.BEDROCK_REGION,
            timeout=float(os.environ.get("BEDROCK_TIMEOUT_SECONDS", "8")),
            max_retries=int(os.environ.get("BEDROCK_MAX_RETRIES", "0")),
        )
    return _client


def warm_up() -> None:
    """Load the Bedrock SDK during Lambda init instead of during the first search."""
    try:
        _get_client()
    except Exception:
        log.exception("Bedrock client could not be created")


def _bedrock_json(system: str, user_payload: dict, schema: dict, max_tokens: int) -> dict:
    global _bedrock_retry_at
    try:
        response = _get_client().messages.create(
            model=config.BEDROCK_MODEL_ID,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        )
    except Exception:
        # No model access, throttled or down: don't make every search wait for it again.
        _bedrock_retry_at = time.monotonic() + config.BEDROCK_COOLDOWN_SECONDS
        raise
    if response.stop_reason == "refusal":
        raise RuntimeError("model refused the request")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("model output was truncated")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def _send(request: urllib.request.Request) -> dict:
    with urllib.request.urlopen(request, timeout=config.GEMINI_TIMEOUT_SECONDS) as response:
        return json.load(response)


def _gemini_json(system: str, user_payload: dict, schema: dict, max_tokens: int) -> dict:
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(user_payload, ensure_ascii=False)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
            "maxOutputTokens": max_tokens + 1024,  # headroom: thinking tokens count too
            "seed": 7,  # steadier answers for the same request
        },
    }
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL_ID}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        # The key goes in a header, never the URL, so it can't end up in logs.
        headers={"Content-Type": "application/json", "x-goog-api-key": config.GEMINI_API_KEY},
    )
    started = time.monotonic()
    try:
        reply = _send(request)
    except urllib.error.HTTPError as e:
        # The free tier is sometimes briefly overloaded; retry once if it said so quickly.
        if e.code != 503 or time.monotonic() - started > 2:
            raise
        time.sleep(0.5)
        reply = _send(request)
    candidate = reply["candidates"][0]
    if candidate.get("finishReason") != "STOP":
        raise RuntimeError(f"Gemini stopped early: {candidate.get('finishReason')}")
    return json.loads("".join(p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought")))


def call_json(system: str, user_payload: dict, schema: dict, max_tokens: int = 600) -> dict:
    """One LLM call that must return JSON matching `schema` (structured outputs)."""
    args = (system, user_payload, schema, max_tokens)
    if not config.GEMINI_API_KEY:
        if time.monotonic() < _bedrock_retry_at:
            raise RuntimeError("Bedrock is cooling down and no Gemini key is set")
        return _bedrock_json(*args)
    if time.monotonic() >= _bedrock_retry_at:
        try:
            return _bedrock_json(*args)
        except Exception as e:
            log.warning("Bedrock failed (%s: %s); trying Gemini", type(e).__name__, e)
    return _gemini_json(*args)
