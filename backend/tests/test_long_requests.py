from app.agent.graph import _REQUEST_CHARS, _fit_after_best
from test_markers import _chunk, _run


def test_only_the_long_passages_are_cut_to_fit_the_request():
    chunks = [_chunk(1, 1000), _chunk(2, 30000), _chunk(3, 30000)]

    prompt, _shown, result = _run(chunks, "Risposta.\nCITATIONS: chunk-2")

    assert len(prompt) <= _REQUEST_CHARS
    assert "1" * 1000 in prompt
    assert "2" * 5000 in prompt and "3" * 5000 in prompt
    # the reader still gets the whole passage with the citation
    assert result["citations"][0]["passage"] == "2" * 30000


def test_the_best_passage_is_cut_last():
    chunks = [{"content": "a" * 3400}, {"content": "b" * 3100}, {"content": "c" * 3100}]
    fitted = _fit_after_best(chunks, 8000)
    assert [len(chunk["content"]) for chunk in fitted] == [3400, 2300, 2300]


def test_a_very_long_best_passage_leaves_the_others_their_room():
    chunks = [{"content": "a" * 12000}, {"content": "b" * 3000}, {"content": "c" * 3000}]
    fitted = _fit_after_best(chunks, 10000)
    assert [len(chunk["content"]) for chunk in fitted] == [5000, 2500, 2500]
