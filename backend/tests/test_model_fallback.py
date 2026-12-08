import httpx
import pytest
from groq import RateLimitError
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from app.agent.graph import groq_complete, groq_stream

_MESSAGES = [{"role": "user", "content": "q"}]


def _rate_limit() -> RateLimitError:
    request = httpx.Request("POST", "https://api.groq.com")
    return RateLimitError("limit", response=httpx.Response(429, request=request), body=None)


def _models(monkeypatch, first_error: Exception) -> list[str]:
    """Replaces Groq with a first model that fails and a second one that answers."""
    asked: list[str] = []

    def build(**options):
        name = options["model_name"]

        def run(_messages):
            asked.append(name)
            if name == "first":
                raise first_error
            return AIMessage(content="answer")

        return RunnableLambda(run)

    monkeypatch.setattr("langchain_groq.ChatGroq", build)
    monkeypatch.setenv("LLM_MODEL", "first")
    monkeypatch.setenv("LLM_FALLBACK_MODEL", "second")
    return asked


def test_rate_limit_moves_to_the_second_model(monkeypatch):
    asked = _models(monkeypatch, _rate_limit())
    assert [piece.content for piece in groq_stream(_MESSAGES)] == ["answer"]
    assert asked == ["first", "second"]
    assert groq_complete(_MESSAGES) == "answer"


def test_other_errors_are_not_hidden_by_the_second_model(monkeypatch):
    asked = _models(monkeypatch, ValueError("broken"))
    with pytest.raises(ValueError):
        list(groq_stream(_MESSAGES))
    assert asked == ["first"]


def test_empty_fallback_setting_leaves_one_model(monkeypatch):
    asked = _models(monkeypatch, _rate_limit())
    monkeypatch.setenv("LLM_FALLBACK_MODEL", "")
    with pytest.raises(RateLimitError):
        groq_complete(_MESSAGES)
    assert asked == ["first"]
