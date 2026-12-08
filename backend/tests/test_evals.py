from evals.score import passed, regressions, score_search, summary

CASE = {
    "question": "Come rinnovo il permesso di soggiorno?",
    "language": "it",
    "topic": "immigrazione",
    "host": "poliziadistato.it",
    "expect": ["60 giorni", "sessanta giorni"],
}
PROFILES = [{"topic": "immigrazione", "embedding": [1.0, 0.0]}]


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
