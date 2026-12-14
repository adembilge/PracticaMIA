from copy import deepcopy

import pytest

from app.agent.history import follow_up_context, resolve_reply, trim_history
from app.agent.notes import SERVER_NOTES


def _msg(i: int, content: str = "x") -> dict:
    return {"role": "user" if i % 2 == 0 else "assistant", "id": f"msg-{i}", "content": content}


def test_trim_history_keeps_last_six_and_caps_content():
    long_content = "a" * 600
    messages = [_msg(i, f"c{i}") for i in range(8)]
    messages[6] = _msg(6, long_content)
    snapshot = deepcopy(messages)
    ids_before = [id(m) for m in messages]

    result = trim_history(messages)

    assert len(result) == 6
    assert [m["id"] for m in result] == [f"msg-{i}" for i in range(2, 8)]
    assert result[4]["content"] == "a" * 500
    assert result[0]["content"] == "c2"
    assert result[-1]["content"] == "c7"
    for i, kept in enumerate(result):
        src_id = 2 + i
        assert kept["role"] == snapshot[src_id]["role"]
        assert kept["id"] == snapshot[src_id]["id"]
    assert messages == snapshot
    assert [id(m) for m in messages] == ids_before
    assert all(result[i] is not messages[2 + i] for i in range(6))


def _turn(question: str, answer: str) -> list[dict]:
    return [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]


def test_a_cut_answer_keeps_the_question_it_ends_with():
    answer = "a" * 600 + "\n\nAre you an EU citizen?"

    result = trim_history([{"role": "assistant", "content": answer}])[0]["content"]

    assert result.endswith("\nAre you an EU citizen?")
    assert len(result) == 500


def test_a_short_reply_takes_the_question_that_led_to_it():
    history = _turn("How do I register for health care?", "**Are you an EU citizen?**")
    history += _turn("No", "Which permit do you hold?")

    assert resolve_reply("work permit", history) == (
        "How do I register for health care?",
        "No\nwork permit",
    )


def test_a_new_question_stands_alone():
    asked = _turn("How do I register?", "Are you an EU citizen?")
    answered = _turn("How do I register?", "Go to the ASL.")

    assert resolve_reply("How do I get SPID?", asked) == ("How do I get SPID?", "")
    assert resolve_reply("work permit", answered) == ("work permit", "")
    assert resolve_reply("work permit", []) == ("work permit", "")


@pytest.mark.parametrize("note", SERVER_NOTES)
def test_a_server_note_does_not_hide_the_question_asked(note):
    asked = _turn("Il mio permesso è scaduto, cosa faccio?", f"Sei cittadino UE?\n\n{note}")

    assert resolve_reply("non UE", asked)[0] == "Il mio permesso è scaduto, cosa faccio?"
    assert resolve_reply("non UE", trim_history(asked))[0] == asked[0]["content"]
    assert trim_history(asked)[1]["content"] == "Sei cittadino UE?"


def test_a_question_in_the_other_language_is_not_a_reply():
    history = _turn("Come rinnovo il permesso di soggiorno?", "Che permesso hai?")

    assert resolve_reply("how much is the car tax", history) == ("how much is the car tax", "")
    assert resolve_reply("Please answer in English", history)[0] == history[0]["content"]
    assert resolve_reply("my permit", history)[0] == history[0]["content"]


_EARLIER = [
    {"role": "user", "content": "How do I renew my residence permit?"},
    {"role": "assistant", "content": "Go to the post office."},
]


@pytest.mark.parametrize(
    "message",
    [
        "and for my wife?",
        "What about my husband?",
        "e per mia moglie?",
        "Anche mia moglie?",
        "how long does it take?",
        "Quanto tempo ci vuole?",
        "quanto costa?",
    ],
)
def test_a_short_follow_up_is_searched_with_the_question_it_belongs_to(message):
    assert follow_up_context(message, _EARLIER) == "How do I renew my residence permit?"


@pytest.mark.parametrize(
    "message",
    [
        "How do I get SPID?",
        "Come si fa l'ISEE?",
        "quanto costa il passaporto?",
        "Per quanto tempo vale il permesso?",
        "When is the deadline for the 730?",
        "and for my wife and the three children who live with us in a flat in Milan?",
    ],
)
def test_a_new_question_borrows_nothing(message):
    assert follow_up_context(message, _EARLIER) == ""


def test_a_follow_up_with_nothing_before_it_borrows_nothing():
    assert follow_up_context("and for my wife?", []) == ""
    assert follow_up_context("and for my wife?", [{"role": "assistant", "content": "Hello"}]) == ""
