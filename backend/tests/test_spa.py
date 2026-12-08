from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import register_spa, STATIC_DIR


def test_spa_serves_index_and_keeps_api(monkeypatch, tmp_path: Path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>PracticaMIA shell</html>", encoding="utf-8")
    monkeypatch.setattr("app.main.STATIC_DIR", static)
    application = FastAPI()

    @application.get("/api/health")
    def health():
        return {"status": "ok", "db": "unconfigured"}

    register_spa(application)
    client = TestClient(application)
    assert client.get("/api/health").json()["db"] == "unconfigured"
    assert "PracticaMIA shell" in client.get("/").text
    assert "PracticaMIA shell" in client.get("/kayit").text


def _spa_client(monkeypatch, tmp_path: Path) -> TestClient:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>PracticaMIA shell</html>", encoding="utf-8")
    (static / "logo.txt").write_text("logo", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("service role", encoding="utf-8")
    monkeypatch.setattr("app.main.STATIC_DIR", static)
    application = FastAPI()
    register_spa(application)
    return TestClient(application)


def test_spa_never_serves_files_outside_the_static_folder(monkeypatch, tmp_path: Path):
    client = _spa_client(monkeypatch, tmp_path)
    assert client.get("/logo.txt").text == "logo"
    for path in ("/%2e%2e/secret.txt", "/static/%2e%2e/secret.txt", "/..%2fsecret.txt"):
        response = client.get(path)
        assert "service role" not in response.text, path


def test_unknown_api_path_is_a_404(monkeypatch, tmp_path: Path):
    client = _spa_client(monkeypatch, tmp_path)
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Not found."}


def test_a_published_page_is_served_at_its_folder(monkeypatch, tmp_path: Path):
    page = tmp_path / "static" / "answers" / "x"
    page.mkdir(parents=True)
    (page / "index.html").write_text("answer page", encoding="utf-8")
    (tmp_path / "static" / "index.html").write_text("shell", encoding="utf-8")
    monkeypatch.setattr("app.main.STATIC_DIR", tmp_path / "static")
    application = FastAPI()
    register_spa(application)
    client = TestClient(application)

    assert client.get("/answers/x").text == "answer page"
    assert client.get("/answers/x/").text == "answer page"
    missing = client.get("/answers/y")
    assert missing.status_code == 404
    assert 'href="/answers"' in missing.text
