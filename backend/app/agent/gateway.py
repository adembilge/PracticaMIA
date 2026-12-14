"""The app's model through Vercel AI Gateway, which speaks the OpenAI streaming format."""

import json

import httpx
from langchain_core.messages import AIMessageChunk

_URL = "https://ai-gateway.vercel.sh/v1/chat/completions"


class GatewayError(RuntimeError):
    pass


def _chunk(event: dict) -> AIMessageChunk | None:
    choices = event.get("choices") or [{}]
    text = (choices[0].get("delta") or {}).get("content") or ""
    reason = choices[0].get("finish_reason")
    metadata = {"finish_reason": reason} if reason else {}
    usage = event.get("usage")
    if usage:
        spent = usage.get("prompt_tokens", 0)
        written = usage.get("completion_tokens", 0)
        return AIMessageChunk(
            content=text,
            response_metadata=metadata,
            usage_metadata={
                "input_tokens": spent,
                "output_tokens": written,
                "total_tokens": spent + written,
            },
        )
    if text or reason:
        return AIMessageChunk(content=text, response_metadata=metadata)
    return None


def gateway_stream(messages: list[dict], key: str, model: str):
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 1600,
        "stream": True,
        "stream_options": {"include_usage": True},
        # Groq first, as without the gateway. "only" would stop at the gateway's own limit of 5 requests
        # a minute on Groq (429); "order" lets another provider of the same model take the rest
        "providerOptions": {"gateway": {"order": ["groq"]}},
    }
    headers = {"Authorization": f"Bearer {key}"}
    with httpx.stream("POST", _URL, headers=headers, json=body, timeout=60.0) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line.removeprefix("data:").strip()
            if data == "[DONE]":
                return
            try:
                event = json.loads(data)
            except ValueError as error:
                raise GatewayError("the gateway sent unreadable data") from error
            if "error" in event:
                raise GatewayError("the gateway reported an error")
            piece = _chunk(event)
            if piece is not None:
                yield piece
    # a stream that just stops would be saved as a whole answer
    raise GatewayError("the gateway stream ended early")
