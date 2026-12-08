from app.agent.graph import _REQUEST_CHARS
from test_markers import _chunk, _run


def test_only_the_long_passages_are_cut_to_fit_the_request():
    chunks = [_chunk(1, 1000), _chunk(2, 30000), _chunk(3, 30000)]

    prompt, _shown, result = _run(chunks, "Risposta.\nCITATIONS: chunk-2")

    assert len(prompt) <= _REQUEST_CHARS
    assert "1" * 1000 in prompt
    assert "2" * 5000 in prompt and "3" * 5000 in prompt
    # the reader still gets the whole passage with the citation
    assert result["citations"][0]["passage"] == "2" * 30000
