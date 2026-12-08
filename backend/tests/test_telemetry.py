import json
import logging
from types import SimpleNamespace
from uuid import uuid4

from test_sse import ChunkRpc, _client, _install_context, _patch_quota, _post

QUESTION = "How do I renew a residence permit?"


def _ask(monkeypatch, caplog, complete, decision=None) -> tuple[dict, str, str]:
    user_id = uuid4()
    client, store = _client(monkeypatch, user_id)
    conv = store.insert_conversation(str(user_id), "New chat")
    _patch_quota(monkeypatch, decision or {"allowed": True, "reason": "ok"})
    _install_context(monkeypatch, complete=complete, rpc=ChunkRpc())
    with caplog.at_level(logging.INFO, logger="practicamia.question"):
        _post(client, conv["id"], QUESTION)
    [record] = [r for r in caplog.records if r.name == "practicamia.question"]
    line = record.getMessage()
    assert str(user_id) not in line and conv["id"] not in line
    return json.loads(line), line, record.levelname


def test_an_answer_is_logged_with_its_tokens_and_without_its_text(monkeypatch, caplog):
    def complete(_messages):
        usage = {"input_tokens": 900, "output_tokens": 100}
        return iter(
            [
                SimpleNamespace(content="Answer text\nCITATIONS: chunk-1", usage_metadata=None),
                SimpleNamespace(content="", usage_metadata=usage),
            ]
        )

    entry, line, level = _ask(monkeypatch, caplog, complete)

    assert level == "INFO"
    assert entry["outcome"] == "answered"
    assert entry["model_calls"] == 1
    assert (entry["input_tokens"], entry["output_tokens"]) == (900, 100)
    assert entry["duration_ms"] >= 0
    assert QUESTION not in line and "Answer text" not in line


def test_a_failure_is_logged_with_its_place_and_without_its_message(monkeypatch, caplog):
    def complete(_messages):
        raise RuntimeError(f"rejected: {QUESTION}")

    entry, line, level = _ask(monkeypatch, caplog, complete)

    assert level == "ERROR"
    assert entry["outcome"] == "error"
    assert entry["error"] == "RuntimeError"
    assert entry["trace"][-1].endswith("complete")
    assert QUESTION not in line


def test_a_refused_question_is_logged(monkeypatch, caplog):
    entry, _line, _level = _ask(
        monkeypatch, caplog, None, {"allowed": False, "reason": "user_daily"}
    )

    assert entry["outcome"] == "quota_user"
    assert entry["model_calls"] == 0
