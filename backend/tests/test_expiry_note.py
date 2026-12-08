import pytest

from app.agent.graph import stream_grounded_answer

_RULE = "quando il permesso di soggiorno sia scaduto da più di sessanta giorni"


class _Embedder:
    def embed_query(self, _text):
        return [1.0, 0.0]


def _rpc(content: str):
    row = {
        "id": "rule-1",
        "content": content,
        "heading": "Art. 13",
        "url": "https://www.normattiva.it/",
        "title": "Testo unico",
        "topic": "immigrazione",
        "fetched_at": "2026-12-01",
        "cosine_similarity": 0.8,
    }
    return lambda *_args: [dict(row)]


def _ask(question: str, content: str, replies: list[str]) -> dict:
    events = list(
        stream_grounded_answer(
            question,
            [],
            _Embedder(),
            lambda _messages: replies.pop(0),
            [{"topic": "immigrazione", "embedding": [1.0, 0.0]}],
            _rpc(content),
        )
    )
    shown = "".join(payload for kind, payload in events if kind == "token")
    assert shown == events[-1][1]["answer"]
    return events[-1][1]


@pytest.mark.parametrize(
    "question",
    ["Mi è scaduto il permesso di soggiorno, cosa faccio?", "My residence permit has expired."],
)
def test_expired_permit_answer_states_and_cites_the_rule(question):
    result = _ask(question, _RULE, ["Text.\nCITATIONS:"])
    assert "(D.lgs. 286/1998)" in result["answer"]
    assert [cite["chunk_id"] for cite in result["citations"]] == ["rule-1"]


def test_rule_cited_by_the_model_is_not_listed_twice():
    result = _ask("My residence permit has expired.", _RULE, ["Text.\nCITATIONS: rule-1"])
    assert len(result["citations"]) == 1


def test_note_survives_a_second_search():
    replies = ["Text.\nCITATIONS:\nREFINE: rinnovo", "Text.\nCITATIONS:"]
    result = _ask("My residence permit has expired.", _RULE, replies)
    assert "sixty days" in result["answer"]


@pytest.mark.parametrize(
    ("question", "content"),
    [
        ("When does my residence permit expire?", _RULE),
        ("My residence permit has expired.", "un altro testo"),
    ],
)
def test_no_note_without_an_expired_permit_or_the_passage(question, content):
    result = _ask(question, content, ["Text.\nCITATIONS:"])
    assert result["answer"] == "Text."
    assert result["citations"] == []
