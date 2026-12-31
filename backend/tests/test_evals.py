from evals.__main__ import GOLDEN, _load_cases
from evals.judge import build_messages, parse_verdict
from evals.score import (
    on_page,
    passed,
    regressions,
    score_answer,
    score_search,
    score_unanswerable,
    summary,
)

CASE = {
    "question": "Come rinnovo il permesso di soggiorno?",
    "language": "it",
    "topic": "immigrazione",
    "host": "poliziadistato.it",
    "expect": ["60 giorni", "sessanta giorni"],
}
PROFILES = [{"topic": "immigrazione", "embedding": [1.0, 0.0]}]
from ingest.answers import EXAMPLES, preset_questions


class Embedder:
    def embed_query(self, _text):
        return [1.0, 0.0]


def _search(url: str, content: str) -> dict:
    row = {
        "id": "1",
        "url": url,
        "content": content,
        "topic": "immigrazione",
        "cosine_similarity": 0.8,
    }
    return score_search(CASE, Embedder(), PROFILES, lambda *_args: [dict(row)])


def test_a_found_source_holding_the_answer_passes():
    result = _search("https://www.poliziadistato.it/x", "Entro Sessanta   giorni.")

    assert (result["rank"], result["fact"], passed(result)) == (1, True, True)


def test_the_right_site_without_the_answer_fails():
    result = _search("https://www.poliziadistato.it/x", "Il rinnovo si chiede in Questura.")

    assert (result["rank"], result["fact"], passed(result)) == (1, False, False)
    assert ("Passages hold the answer", "0/1") in summary([result])


def test_another_site_is_not_the_expected_source():
    result = _search("https://example.org/x", "60 giorni")

    assert result["rank"] is None
    assert not passed(result)


def test_only_a_question_that_used_to_pass_is_a_regression():
    good = _search("https://www.poliziadistato.it/x", "60 giorni")
    bad = _search("https://www.poliziadistato.it/x", "niente")

    assert regressions({"q": bad}, {"q": good}) == ["q"]
    assert regressions({"q": bad}, {"q": bad}) == []
    assert regressions({"q": good}, {}) == []
    # a run with the model is compared with a search-only baseline on the search checks
    assert regressions({"q": {**good, "cited": False}}, {"q": good}) == []


def test_a_page_can_be_one_article_of_a_law():
    law = {"url": "https://www.normattiva.it/x?legge;91", "heading": "Art. 9-bis"}

    assert on_page(law, ["legge;91|Art. 9-bis"])
    assert on_page(law, ["altro", "legge;91"])
    assert not on_page(law, ["legge;91|Art. 9"])
    assert not on_page(law, ["legge;92|Art. 9-bis"])


def test_the_right_site_on_another_page_fails():
    case = {**CASE, "pages": ["/articolo/225"]}
    row = {
        "id": "1",
        "url": "https://www.poliziadistato.it/articolo/214",
        "content": "60 giorni",
        "topic": "immigrazione",
        "cosine_similarity": 0.8,
    }

    result = score_search(case, Embedder(), PROFILES, lambda *_args: [dict(row)])

    assert (result["rank"], result["page"], passed(result)) == (1, None, False)
    assert ("Expected page found", "0/1") in summary([result])


def _unanswerable(reply: str) -> dict:
    case = {"question": "Quanto costa in media un affitto a Milano?", "language": "it"}
    row = {
        "id": "1",
        "url": "https://www.agenziaentrate.gov.it/x",
        "content": "Registrazione del contratto.",
        "heading": "",
        "title": "Affitto",
        "topic": "immigrazione",
        "fetched_at": "2026-11-01",
        "cosine_similarity": 0.8,
    }
    return score_unanswerable(
        case, Embedder(), PROFILES, lambda *_args: [dict(row)], lambda _messages: reply
    )


def test_an_answer_saying_the_sources_do_not_hold_it_passes():
    for reply in (
        "Le pagine ufficiali indicizzate non lo riportano.\nCITATIONS:",
        "The indexed official pages do not state this.\nCITATIONS:",
    ):
        result = _unanswerable(reply)
        assert (result["declined"], passed(result)) == (True, True), reply


def test_an_invented_answer_to_an_unanswerable_question_fails():
    result = _unanswerable("In media 900 euro al mese. Non servono altri documenti.\nCITATIONS: 1")

    assert (result["declined"], passed(result)) == (False, False)
    assert ("Says it does not know", "0/1") in summary([result])


def test_an_expected_page_on_another_site_is_the_expected_source():
    case = {**CASE, "pages": ["normattiva.it/legge"]}
    row = {
        "id": "1",
        "url": "https://www.normattiva.it/legge",
        "content": "60 giorni",
        "topic": "immigrazione",
        "cosine_similarity": 0.8,
    }

    result = score_search(case, Embedder(), PROFILES, lambda *_args: [dict(row)])

    assert (result["rank"], result["page"], passed(result)) == (1, 1, True)


def test_other_ways_of_saying_it_is_not_there_count():
    for reply in (
        "Non è indicato nelle fonti.\nCITATIONS:",
        "This is not stated in the indexed official pages.\nCITATIONS:",
        "L'importo non è riportato nelle pagine ufficiali.\nCITATIONS:",
    ):
        assert _unanswerable(reply)["declined"], reply


def _judged(verdict: str) -> dict:
    row = {
        "id": "11111111",
        "url": "https://www.poliziadistato.it/x",
        "content": "Entro 60 giorni.",
        "heading": "",
        "title": "Rinnovo",
        "topic": "immigrazione",
        "fetched_at": "2026-11-01",
        "cosine_similarity": 0.8,
    }
    return score_answer(
        CASE,
        Embedder(),
        PROFILES,
        lambda *_args: [dict(row)],
        lambda _messages: "Entro 60 giorni.\nCITATIONS: 11111111",
        lambda _messages: verdict,
    )


def test_a_supported_and_correct_answer_passes():
    result = _judged('{"claims": [{"claim": "60 days", "supported": true}], "correct": true}')

    assert (result["supported"], result["correct"]) == (True, True)
    assert ("Claims supported", "1/1") in summary([{"language": True, **result}])


def test_an_unsupported_claim_fails_the_answer():
    result = _judged(
        '<think>{}</think>```json\n{"claims": [{"claim": "costs 40 euro", "supported": false}],'
        ' "correct": false}\n```'
    )

    assert (result["supported"], result["correct"]) == (False, False)
    assert result["unsupported"] == ["costs 40 euro"]
    assert not passed({"language": True, **result})


def test_the_judge_sees_the_cited_passages_cut_to_fit_a_request():
    messages = build_messages("q", "a", [{"passage": "x" * 40000}], [])

    assert sum(len(message["content"]) for message in messages) < 16000
    assert "REFERENCE\n" not in messages[1]["content"]


def test_an_unusable_verdict_is_an_error_not_a_failed_answer():
    try:
        parse_verdict("I cannot judge this.")
    except ValueError:
        return
    raise AssertionError("no error")


def test_every_pre_printed_question_is_a_golden_question():
    """What the app suggests to ask must be checked like any other question."""
    golden = {case["question"] for case in _load_cases(GOLDEN)}
    shown = preset_questions(EXAMPLES.read_text("utf-8"))

    assert [question for _language, question in shown if question not in golden] == []

