import pytest

from app.agent.graph import stream_grounded_answer
from app.agent.parse import clean_answer, parse_generation


class Embedder:
    def embed_query(self, _text):
        return [1.0, 0.0]


def _chunk(number: int, size: int) -> dict:
    return {
        "id": f"chunk-{number}",
        "content": str(number) * size,
        "heading": "",
        "url": f"https://example.gov.it/x{number}",
        "title": "Pagina",
        "topic": "immigrazione",
        "fetched_at": "2026-11-01",
        "cosine_similarity": 0.8,
    }


def _run(chunks: list[dict], reply: str) -> tuple[str, str, dict]:
    sent = []

    def complete(messages):
        sent.extend(messages)
        return reply

    events = list(
        stream_grounded_answer(
            "Come rinnovo il permesso di soggiorno?",
            [],
            Embedder(),
            complete,
            [{"topic": "immigrazione", "embedding": [1.0, 0.0]}],
            lambda *_args: [dict(chunk) for chunk in chunks],
        )
    )
    shown = "".join(payload for kind, payload in events if kind == "token")
    return "".join(message["content"] for message in sent), shown, events[-1][1]


@pytest.mark.parametrize("marker", ["CITATIONS", "**CITATIONS**", "CITATIONS\n", "REFINE"])
def test_a_marker_without_its_colon_is_not_shown(marker):
    _prompt, shown, result = _run([_chunk(1, 100)], f"Risposta.\n\n{marker}")

    assert shown.strip() == "Risposta."
    assert result["answer"] == "Risposta."


def test_the_word_inside_a_sentence_stays():
    answer, _ids, _refine = parse_generation("CITATIONS are listed below.\nCITATIONS: a")

    assert answer == "CITATIONS are listed below."


@pytest.mark.parametrize("tail", ["\u202fCITATIONS:,", "\u202f[CITATIONS:,]", " [CITATIONS:]", "\u00a0CITATIONS: a1", "\u202f(CITATIONS:,)"])
def test_a_marker_after_a_narrow_space_or_in_brackets_is_not_shown(tail):
    answer, _ids, _refine = parse_generation("Risposta." + tail)

    assert answer == "Risposta."


def test_an_id_cut_short_with_dots_is_removed():
    ids = ["c2d1006a-1111-2222-3333-444444444444"]
    assert clean_answer("One source (c2d1006a\u2011\u2026) says so.", ids) == "One source says so."
    assert clean_answer("Reference (deadbeef...) stays.", ids) == "Reference (deadbeef...) stays."
    # as two published answers had it: part of the next group, then a zero-width space
    assert clean_answer("Use SPID (c2d1006a\u2011a\u2026\u200b).", ids) == "Use SPID."


def test_an_id_mark_with_invisible_spaces_is_removed_whole():
    chunk_id = "c2d1006a-1111-2222-3333-444455556666"
    text = f"Entra con SPID (\u200bid:\u200b{chunk_id}\u200b)."

    assert clean_answer(text, [chunk_id]) == "Entra con SPID."
