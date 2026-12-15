import pytest

from app import answers, auth


@pytest.fixture(autouse=True)
def confirmed_accounts(monkeypatch):
    """Every test user has a confirmed address, unless a test says otherwise."""
    monkeypatch.setattr(auth, "_CONFIRMED", set())
    monkeypatch.setattr(auth, "email_confirmed", lambda _user_id: True)


@pytest.fixture(autouse=True)
def no_published_answers(monkeypatch, tmp_path_factory):
    """Publishing an answer must not change what the other tests see for the same question."""
    monkeypatch.setattr(answers, "PAGES_DIR", tmp_path_factory.mktemp("no_answers"))
