"""Thin wrapper around Claude on Amazon Bedrock (Anthropic SDK, Bedrock Mantle client)."""
from __future__ import annotations

import json
import os

import config

_client = None


def _get_client():
    global _client
    if _client is None:
        from anthropic import AnthropicBedrockMantle  # imported lazily: not needed in rules mode

        # At defaults, worst case is two 8s calls per search (16s total), below
        # Lambda's 29s timeout and API Gateway's 30s limit.
        _client = AnthropicBedrockMantle(
            aws_region=config.BEDROCK_REGION,
            timeout=float(os.environ.get("BEDROCK_TIMEOUT_SECONDS", "8")),
            max_retries=int(os.environ.get("BEDROCK_MAX_RETRIES", "0")),
        )
    return _client


def call_json(system: str, user_payload: dict, schema: dict, max_tokens: int = 600) -> dict:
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
