import pytest

from app.agent.parse import clean_answer, parse_generation, validate_citations


def test_parse_citations_and_refine():
    raw = "Renew at the Questura.\nCITATIONS: aaa, bbb\nREFINE: rinnovo permesso"
    answer, ids, refine = parse_generation(raw)
    assert answer == "Renew at the Questura."
    assert ids == ["aaa", "bbb"]
    assert refine == "rinnovo permesso"


def test_parse_without_refine():
    answer, ids, refine = parse_generation("Testo.\nCITATIONS: aaa")
    assert refine is None
    assert ids == ["aaa"]


def test_parse_without_marker():
    answer, ids, refine = parse_generation("Solo testo.")
    assert answer == "Solo testo."
    assert ids == []
    assert refine is None


def test_empty_refine_is_none():
    _answer, _ids, refine = parse_generation("Testo.\nCITATIONS:\nREFINE:   ")
    assert refine is None


def test_validate_drops_unknown_ids():
    chunks = [
        {
            "id": "aaa",
            "title": "T",
            "url": "https://www.poliziadistato.it/articolo/225",
            "heading": "H",
            "fetched_at": "2026-11-01",
        }
    ]
    cites = validate_citations(["aaa", "fake"], chunks)
    assert [item["chunk_id"] for item in cites] == ["aaa"]
    assert cites[0]["url"].endswith("/225")


def _chunk(chunk_id: str) -> dict:
    return {
        "id": chunk_id,
        "title": "T",
        "url": "https://www.poliziadistato.it/articolo/225",
        "heading": "H",
        "fetched_at": "2026-11-01",
    }


def test_validate_keeps_the_topic_of_a_chunk():
    cites = validate_citations(["aaa"], [{**_chunk("aaa"), "topic": "fisco"}])
    assert cites[0]["topic"] == "fisco"


def test_validate_keeps_the_text_of_a_chunk():
    cites = validate_citations(["aaa"], [{**_chunk("aaa"), "content": "Testo."}])
    assert cites[0]["passage"] == "Testo."


def test_validate_accepts_a_unique_shortened_id():
    chunks = [
        _chunk("c29af472-5eb9-4971-83f8-0e2fa4c3a4fe"),
        _chunk("3d841369-61ae-4194-b3d0-b04fbf96887a"),
    ]
    cites = validate_citations(["c29af472", "3d841369"], chunks)
    assert [c["chunk_id"] for c in cites] == [chunks[0]["id"], chunks[1]["id"]]


def test_validate_rejects_ambiguous_or_short_prefixes_and_duplicates():
    chunks = [_chunk("abcdef12-0000"), _chunk("abcdef12-1111")]
    assert validate_citations(["abcdef12"], chunks) == []
    assert validate_citations(["abc"], chunks) == []
    single = [_chunk("abcdef12-0000")]
    assert len(validate_citations(["abcdef12", "abcdef12-0000"], single)) == 1


def test_clean_answer_removes_a_bare_url():
    assert clean_answer("See https://evil.example/a please.") == "See  please."
    assert clean_answer("See www.evil.example/a.") == "See ."


@pytest.mark.parametrize(
    "text",
    [
        "Use the portal (https://a.example/x) with SPID.",
        "Use the portal ( www.a.example ) with SPID.",
        "Use the portal <https://a.example/x> with SPID.",
        "Use the [portal](https://a.example/x) with SPID.",
        "Use the portal【e61bc659-2e5d】 with SPID.",
    ],
)
def test_clean_answer_leaves_no_broken_brackets(text):
    assert clean_answer(text) == "Use the portal with SPID."


def test_clean_answer_keeps_the_bracket_around_other_words():
    assert clean_answer("The portal (see https://a.example/x) is free.") == "The portal (see ) is free."


def test_parse_generation_strips_model_url_and_keeps_citation_id():
    raw = "See https://evil.example/a\nCITATIONS: chunk-1"
    answer, ids, refine = parse_generation(raw)
    assert "evil.example" not in answer
    assert ids == ["chunk-1"]
    assert refine is None


@pytest.mark.parametrize(
    "marker",
    ["**CITATIONS:** a1,b2", "**CITATIONS**: `a1`, `b2`", "> CITATIONS: a1,b2", "CITATIONS: [a1],[b2]"],
)
def test_decorated_marker_is_read_and_hidden(marker):
    answer, ids, _refine = parse_generation(f"Answer.\n\n{marker}")
    assert answer == "Answer."
    assert ids == ["a1", "b2"]


_ID_A = "27e009eb-6561-4efe-9c7b-7f3b6b9443f0"
_ID_B = "c9e3bd0e‑887c‑43e6‑84ab‑d739f57d407e"


@pytest.mark.parametrize(
    "mark",
    [f"(vedi **{_ID_A}**)", f"[{_ID_B}]", f"(see {_ID_A}, {_ID_B})", f"**{_ID_B}**"],
)
def test_clean_answer_removes_source_ids(mark):
    assert clean_answer(f"The card is free {mark}.") == "The card is free."


def test_cited_id_with_typographic_hyphens_is_read():
    _answer, ids, _refine = parse_generation(f"Answer.\nCITATIONS: {_ID_B}")
    assert ids == [_ID_B.replace("‑", "-")]


def test_ids_written_with_their_label_are_read():
    _answer, ids, _refine = parse_generation("Text\n**CITATIONS:** id: abc, id: def")
    assert ids == ["abc", "def"]
