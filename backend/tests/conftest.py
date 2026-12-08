import pytest

from app import answers


@pytest.fixture(autouse=True)
def no_published_answers(monkeypatch, tmp_path_factory):
    """Publishing an answer must not change what the other tests see for the same question."""
    monkeypatch.setattr(answers, "PAGES_DIR", tmp_path_factory.mktemp("no_answers"))
