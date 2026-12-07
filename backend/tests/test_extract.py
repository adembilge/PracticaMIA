from ingest import extract as extract_mod
from ingest.extract import extract_html


def _words(n: int) -> str:
    return " ".join(f"parola{i}" for i in range(n))


def _patch(monkeypatch, default: str | None, recall: str | None):
    def fake_extract(body, url=None, output_format="txt", favor_recall=False):
        return recall if favor_recall else default

    monkeypatch.setattr(extract_mod.trafilatura, "extract", fake_extract)
    monkeypatch.setattr(extract_mod.trafilatura, "extract_metadata", lambda *a, **k: None)


def test_recall_mode_is_used_when_the_default_text_is_short(monkeypatch):
    _patch(monkeypatch, _words(50), _words(900))
    _title, text = extract_html(b"<html></html>", "https://www.normattiva.it/x")
    assert len(text.split()) == 900


def test_default_text_is_kept_when_it_is_long_enough(monkeypatch):
    _patch(monkeypatch, _words(300), _words(900))
    _title, text = extract_html(b"<html></html>", "https://www.inps.it/x")
    assert len(text.split()) == 300


def test_recall_mode_never_shortens_the_text(monkeypatch):
    _patch(monkeypatch, _words(150), _words(20))
    _title, text = extract_html(b"<html></html>", "https://www.inps.it/x")
    assert len(text.split()) == 150


def test_nothing_extracted_gives_empty_text(monkeypatch):
    _patch(monkeypatch, None, None)
    assert extract_html(b"<html></html>", "https://www.inps.it/x") == ("", "")
