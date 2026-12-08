import httpx
import pytest
from langchain_core.messages import AIMessageChunk

from app.agent.gateway import GatewayError, gateway_stream
from app.agent.graph import answer_stream

_MESSAGES = [{"role": "user", "content": "q"}]


def _serve(monkeypatch, status: int, *lines: str) -> None:
    def handle(_request):
        return httpx.Response(status, text="\n\n".join(lines))

    client = httpx.Client(transport=httpx.MockTransport(handle))
    monkeypatch.setattr("httpx.stream", lambda *args, **kw: client.stream(*args, **kw))


def _keys(monkeypatch, gateway: str = "key") -> None:
    monkeypatch.setenv("AI_GATEWAY_API_KEY", gateway)
    monkeypatch.setenv("GROQ_API_KEY", "groq")
    monkeypatch.setattr(
        "app.agent.graph.groq_stream", lambda _messages: [AIMessageChunk(content="groq")]
    )


def _texts(pieces) -> list[str]:
    return [piece.content for piece in pieces]


_WORD = 'data: {"choices": [{"delta": {"content": "Hi"}}]}'
_USAGE = 'data: {"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}}'


def test_stream_gives_text_and_token_counts(monkeypatch):
    _serve(monkeypatch, 200, _WORD, _USAGE, "data: [DONE]")
    pieces = list(gateway_stream(_MESSAGES, "key", "model"))
    assert _texts(pieces) == ["Hi", ""]
    assert pieces[1].usage_metadata["input_tokens"] == 7
    assert pieces[1].usage_metadata["output_tokens"] == 2


def test_a_cut_stream_is_an_error(monkeypatch):
    _serve(monkeypatch, 200, _WORD)
    with pytest.raises(GatewayError):
        list(gateway_stream(_MESSAGES, "key", "model"))


def test_a_refused_request_goes_to_groq(monkeypatch):
    _keys(monkeypatch)
    _serve(monkeypatch, 402)
    assert _texts(answer_stream(_MESSAGES)) == ["groq"]


def test_a_failure_after_the_first_words_is_not_answered_twice(monkeypatch):
    _keys(monkeypatch)
    _serve(monkeypatch, 200, _WORD)
    with pytest.raises(GatewayError):
        list(answer_stream(_MESSAGES))


def test_without_a_gateway_key_groq_answers(monkeypatch):
    _keys(monkeypatch, gateway="")
    assert _texts(answer_stream(_MESSAGES)) == ["groq"]
