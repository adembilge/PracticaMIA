from app.agent.prompt import build_prompt


def test_prompt_locks_language_and_chunk_id():
    state = {
        "question": "How do I renew?",
        "language": "en",
        "history": [{"role": "user", "content": "earlier"}],
        "chunks": [{"id": "chunk-1", "title": "Permesso", "fetched_at": "2026-11-01", "heading": "Rinnovo", "content": "testo"}],
    }
    messages = build_prompt(state)
    assert messages[0]["role"] == "system"
    assert "Write in English." in messages[0]["content"]
    assert "Do not write a URL." in messages[0]["content"]
    assert "id: chunk-1" in messages[1]["content"]
    assert "earlier" in messages[1]["content"]

def test_prompt_does_not_let_the_model_invent_a_wait_or_name_the_pages_as_the_users():
    state = {"question": "How long does it take?", "language": "en", "history": [], "chunks": []}
    system = build_prompt(state)[0]["content"]
    assert "Do not say that it varies by office, region or ASL" in system
    assert "never write \"the pages you\nprovided\"" in system
