"""Thin wrapper around Claude on Amazon Bedrock (Anthropic SDK, Bedrock Mantle client)."""
from __future__ import annotations

import json

import config

_client = None


def _get_client():
    global _client
    if _client is None:
        from anthropic import AnthropicBedrockMantle  # imported lazily: not needed in rules mode

        _client = AnthropicBedrockMantle(aws_region=config.BEDROCK_REGION)
    return _client


def call_json(system: str, user_payload: dict, schema: dict, max_tokens: int = 4000) -> dict:
    """One Claude call that must return JSON matching `schema` (structured outputs)."""
    response = _get_client().messages.create(
        model=config.BEDROCK_MODEL_ID,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("model refused the request")
    if response.stop_reason == "max_tokens":
        raise RuntimeError("model output was truncated")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)
