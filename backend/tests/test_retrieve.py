import pytest

from app.rag.retrieve import _one_part_each, portal_reply, retrieve_chunks, route_topic


def test_route_picks_close_topic():
    profiles = [
        {"topic": "anagrafe", "embedding": [1.0, 0.0]},
        {"topic": "fisco", "embedding": [0.0, 1.0]},
    ]
    assert route_topic([0.9, 0.1], profiles) == "anagrafe"


def test_route_general_below_threshold():
    profiles = [{"topic": "anagrafe", "embedding": [1.0, 0.0]}]
    assert route_topic([0.0, 1.0], profiles) == "genel"


def test_route_general_when_two_topics_are_nearly_as_close():
    profiles = [
        {"topic": "anagrafe", "embedding": [1.0, 0.0]},
        {"topic": "immigrazione", "embedding": [0.9, 0.436]},
    ]
    # the question is almost as close to the second subject as to the first
    assert route_topic([1.0, 0.25], profiles) == "genel"
    assert route_topic([1.0, 0.0], profiles) == "anagrafe"


def test_route_general_empty_profiles():
    assert route_topic([1.0, 0.0], []) == "genel"


class FakeEmbedder:
    def __init__(self, vector: list[float] | None = None) -> None:
        self.vector = vector or [0.1, 0.2]
        self.queries: list[str] = []

    def embed_query(self, query: str) -> list[float]:
        self.queries.append(query)
        return self.vector


class RecordingRpc:
    def __init__(self, responses: list, *, raises_on: set[tuple[str, str]] | None = None) -> None:
        self.calls: list[tuple] = []
        self._responses = list(responses)
        self._raises_on = raises_on or set()
        self._call_index = 0

    def __call__(self, embedding, query_text, topic_filter, match_count):
        self.calls.append((embedding, query_text, topic_filter, match_count))
        key = (query_text, topic_filter)
        if key in self._raises_on:
            raise RuntimeError("rpc failed")
        if self._call_index < len(self._responses):
            row = self._responses[self._call_index]
            self._call_index += 1
            return row
        return []


def test_retrieve_genel_uses_empty_topic_filter_and_match_count_with_spares():
    rpc = RecordingRpc([[]])
    embedder = FakeEmbedder()
    result = retrieve_chunks("Come cambio residenza?", "genel", embedder, rpc)
    assert result == []
    assert len(rpc.calls) == 1
    assert rpc.calls[0][2] == ""
    assert rpc.calls[0][3] == 12
    assert embedder.queries == ["Come cambio residenza?"]


def test_retrieve_specific_topic_also_searches_all_topics():
    rpc = RecordingRpc([[], [{"id": "1", "cosine_similarity": "0.5"}]])
    embedder = FakeEmbedder()
    result = retrieve_chunks("tax question", "fisco", embedder, rpc)
    assert len(rpc.calls) == 2
    assert rpc.calls[0][2] == "fisco"
    assert rpc.calls[1][2] == ""
    assert rpc.calls[1][1] == "tax question"
    assert result[0]["cosine_similarity"] == 0.5


def test_retrieve_rpc_retry_short_query_on_exception():
    long_query = " ".join(f"word{i}" for i in range(20))
    short_query = " ".join(f"word{i}" for i in range(12))

    class SelectiveRpc:
        def __init__(self) -> None:
            self.calls: list[tuple] = []

        def __call__(self, embedding, query_text, topic_filter, match_count):
            self.calls.append((query_text, topic_filter, match_count))
            if query_text == long_query and topic_filter == "anagrafe":
                raise RuntimeError("rpc failed")
            return [{"id": "1", "cosine_similarity": "0.8"}]

    rpc = SelectiveRpc()
    embedder = FakeEmbedder()
    result = retrieve_chunks(long_query, "anagrafe", embedder, rpc)
    assert len(result) == 1
    assert rpc.calls[:2] == [(long_query, "anagrafe", 12), (short_query, "anagrafe", 12)]
    assert rpc.calls[2:] == [(long_query, "", 12)]


def test_retrieve_raises_when_the_routed_search_keeps_failing():
    calls = []

    def rpc(_embedding, query_text, topic_filter, _count):
        calls.append((query_text, topic_filter))
        raise RuntimeError("rpc failed")

    # an outage must not read as "the official pages do not state this"
    with pytest.raises(RuntimeError, match="rpc failed"):
        retrieve_chunks("fail", "fisco", FakeEmbedder(), rpc)
    assert calls == [("fail", "fisco"), ("fail", "fisco")]


def test_retrieve_keeps_low_similarity_rows():
    rpc = RecordingRpc([[{"id": "x", "cosine_similarity": "0.15"}]])
    embedder = FakeEmbedder()
    rows = retrieve_chunks("q", "sanita", embedder, rpc)
    assert rows[0]["cosine_similarity"] == 0.15
    assert isinstance(rows[0]["cosine_similarity"], float)


def test_portal_reply_english():
    text, cites = portal_reply("immigrazione", "en")
    assert "https://www.poliziadistato.it/articolo/225" in text
    assert (
        text
        == "The indexed official pages do not state this. Start from Polizia di Stato: https://www.poliziadistato.it/articolo/225"
    )
    assert cites[0]["chunk_id"] == ""
    assert cites[0]["fetched_at"] == ""
    assert cites[0]["title"] == "Polizia di Stato"
    assert cites[0]["url"] == "https://www.poliziadistato.it/articolo/225"
    assert cites[0]["heading"] == ""


def test_portal_reply_italian():
    text, cites = portal_reply("fisco", "it")
    assert (
        text
        == "Le pagine ufficiali indicizzate non lo riportano. Parti da Agenzia delle Entrate: https://www.agenziaentrate.gov.it/"
    )
    assert cites[0]["title"] == "Agenzia delle Entrate"


def test_portal_reply_general():
    text, _cites = portal_reply("genel", "it")
    assert text.split()[-1] == "https://www.interno.gov.it/"


def test_portal_reply_unknown_topic_uses_general_portal():
    text, cites = portal_reply("nonexistent", "en")
    assert text.split()[-1] == "https://www.interno.gov.it/"
    assert cites[0]["title"] == "Ministero dell'Interno"


def test_repeated_text_does_not_take_two_places():
    rows = [
        {"id": str(i), "content": content, "cosine_similarity": 0.9}
        for i, content in enumerate(["uno", "uno  ", "due", "tre", "quattro", "cinque"])
    ]
    result = retrieve_chunks("q", "fisco", FakeEmbedder(), lambda *_args: rows)
    assert [row["id"] for row in result] == ["0", "2", "3", "4"]


def test_everyday_word_is_searched_by_the_official_term():
    rpc = RecordingRpc([[]])
    embedder = FakeEmbedder()
    retrieve_chunks("Come assumo una Badante?", "genel", embedder, rpc)
    assert embedder.queries == ["Come assumo una lavoratore domestico?"]
    assert rpc.calls[0][1] == "Come assumo una lavoratore domestico?"


@pytest.mark.parametrize(
    ("asked", "searched"),
    [
        ("Come chiudo la mia ditta?", "Come chiudo la mia impresa individuale?"),
        ("La mia ditta non mi paga", "La mia ditta non mi paga"),
        (
            "Posso avere la NASpI tutta insieme?",
            "Posso avere la NASpI anticipata in un'unica soluzione?",
        ),
        ("Devo portare i documenti tutta insieme?", "Devo portare i documenti tutta insieme?"),
        (
            "Devo rinunciare al mio passaporto di origine?",
            "Devo rinunciare o conservare la cittadinanza di origine (doppia cittadinanza)?",
        ),
    ],
)
def test_everyday_phrases_are_searched_as_the_pages_word_them(asked, searched):
    embedder = FakeEmbedder()
    retrieve_chunks(asked, "genel", embedder, RecordingRpc([[]]))
    assert embedder.queries == [searched]


def _rows(topic: str, similarity: float, *ids: str) -> list[dict]:
    return [{"id": i, "content": i, "topic": topic, "cosine_similarity": similarity} for i in ids]


def _search(routed: list[dict], others: list[dict]) -> list[str]:
    rpc = RecordingRpc([routed, others])
    return [row["id"] for row in retrieve_chunks("q", "fisco", FakeEmbedder(), rpc)]


def test_closer_passages_from_another_topic_follow_the_first_routed_one():
    routed = _rows("fisco", 0.55, "a", "b", "c", "d")
    others = _rows("casa", 0.65, "x", "y", "z")
    assert _search(routed, others) == ["a", "x", "y", "b"]


def test_passage_nearly_as_close_from_another_topic_gets_a_place():
    # the routed subject may have four near-copies of one page, and the law is filed elsewhere
    routed = _rows("fisco", 0.60, "a", "b", "c", "d")
    assert _search(routed, _rows("casa", 0.55, "x")) == ["a", "x", "b", "c"]


def test_passage_clearly_farther_from_another_topic_is_left_out():
    routed = _rows("fisco", 0.60, "a", "b", "c", "d")
    assert _search(routed, _rows("casa", 0.50, "x")) == ["a", "b", "c", "d"]


def test_routed_passage_found_again_is_not_counted_as_another_topic():
    routed = _rows("fisco", 0.60, "a", "b", "c", "d")
    assert _search(routed, _rows("fisco", 0.90, "e")) == ["a", "b", "c", "d"]


@pytest.mark.parametrize(
    "question",
    ["Mi è scaduto il permesso di soggiorno, cosa faccio?", "My residence permit has expired."],
)
def test_expired_permit_also_gets_the_expiry_rule(question):
    def rpc(_embedding, text, _topic, _count):
        if text.startswith("espulsione"):
            return _rows("immigrazione", 0.5, "rule")
        return _rows("immigrazione", 0.6, "a", "b", "c", "d")

    result = retrieve_chunks(question, "immigrazione", FakeEmbedder(), rpc)
    assert [row["id"] for row in result] == ["a", "rule", "b", "c"]


def test_question_about_when_a_permit_expires_is_searched_once():
    embedder = FakeEmbedder()
    retrieve_chunks("When does my permit expire?", "genel", embedder, RecordingRpc([[]]))
    assert embedder.queries == ["When does my permit expire?"]


def test_routed_topic_results_survive_a_failed_search_of_all_topics():
    def rpc(_embedding, _text, topic_filter, _count):
        if not topic_filter:
            raise RuntimeError("rpc failed")
        return _rows("fisco", 0.6, "a", "b")

    result = retrieve_chunks("q", "fisco", FakeEmbedder(), rpc)
    assert [row["id"] for row in result] == ["a", "b"]


def _row(url: str, heading: str, rowid: str) -> dict:
    return {"id": rowid, "url": url, "heading": heading}


def test_one_part_of_a_page_or_an_article_is_kept():
    law = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:1998-07-25;286"
    rows = [
        _row(law, "Art. 34", "a"),
        _row("https://asl.example/faq", "First question", "b"),
        _row(law, "Art. 34", "c"),
        _row(law, "Art. 35", "d"),
        _row("https://asl.example/faq", "Second question", "e"),
    ]
    assert [row["id"] for row in _one_part_each(rows)] == ["a", "b", "d"]


def test_a_part_already_taken_is_not_taken_again():
    taken = [_row("https://asl.example/faq", "First question", "x")]
    rows = [_row("https://asl.example/faq", "Other", "y"), _row("https://other.example", "", "z")]
    assert [row["id"] for row in _one_part_each(rows, taken=taken)] == ["z"]

