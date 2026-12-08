from types import SimpleNamespace
from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from app.main import http_exception_handler


def test_export_account_reads_only_own_rows(monkeypatch):
    user_id = uuid4()
    filters = []
    rows = {
        "conversations": [
            {
                "title": "Chat",
                "messages": [
                    {"content": "second", "created_at": "2026-12-02"},
                    {"content": "first", "created_at": "2026-12-01"},
                ],
            }
        ],
        "usage_daily": [{"day": "2026-12-01", "request_count": 1}],
    }

    class Query:
        def __init__(self, name):
            self.name = name
        def select(self, columns):
            return self
        def eq(self, column, value):
            filters.append((self.name, column, value))
            return self
        def order(self, column):
            return self
        def range(self, first, last):
            return self
        def execute(self):
            return SimpleNamespace(data=rows[self.name])

    class FakeClient:
        def table(self, name):
            return Query(name)

    async def fake_user():
        return user_id

    monkeypatch.setattr("app.api.account.get_supabase", lambda: FakeClient())

    from app.auth import current_user_id
    from app.api.account import router
    application = FastAPI()
    application.dependency_overrides[current_user_id] = fake_user
    application.include_router(router)
    response = TestClient(application).get("/api/account/export")
    assert response.status_code == 200
    body = response.json()
    assert [m["content"] for m in body["chats"][0]["messages"]] == ["first", "second"]
    assert body["questions_per_day"] == rows["usage_daily"]
    assert filters == [
        ("conversations", "user_id", str(user_id)),
        ("usage_daily", "user_id", str(user_id)),
    ]


def test_delete_account_removes_the_user_and_the_database_cascades(monkeypatch):
    user_id = uuid4()
    calls = []

    class FakeAdmin:
        def delete_user(self, value):
            calls.append(("user", value))

    class FakeAuth:
        admin = FakeAdmin()

    class FakeClient:
        auth = FakeAuth()
        def table(self, name):
            calls.append(("table", name))
            return self
        def delete(self):
            return self
        def eq(self, column, value):
            calls.append((column, str(value)))
            return self
        def execute(self):
            return None

    async def fake_user():
        return user_id

    monkeypatch.setattr("app.api.account.get_supabase", lambda: FakeClient())
    monkeypatch.setattr("app.api.account.current_user_id", fake_user)

    from app.auth import current_user_id as auth_current_user_id
    from app.api.account import router
    application = FastAPI()
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.dependency_overrides[auth_current_user_id] = fake_user
    application.include_router(router)
    response = TestClient(application).delete("/api/account")
    assert response.status_code == 204
    assert calls == [("user", str(user_id))]


def test_delete_account_upstream_failure(monkeypatch):
    user_id = uuid4()
    calls = []

    class FakeAdmin:
        def delete_user(self, value):
            calls.append(("user", value))
            raise RuntimeError("supabase admin unavailable")

    class FakeAuth:
        admin = FakeAdmin()

    class FakeClient:
        auth = FakeAuth()
        def table(self, name):
            calls.append(("table", name))
            return self
        def delete(self):
            return self
        def eq(self, column, value):
            calls.append((column, str(value)))
            return self
        def execute(self):
            return None

    async def fake_user():
        return user_id

    monkeypatch.setattr("app.api.account.get_supabase", lambda: FakeClient())
    monkeypatch.setattr("app.api.account.current_user_id", fake_user)

    from app.auth import current_user_id as auth_current_user_id
    from app.api.account import router
    application = FastAPI()
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.dependency_overrides[auth_current_user_id] = fake_user
    application.include_router(router)
    response = TestClient(application).delete("/api/account")
    assert response.status_code == 502
    assert response.json() == {
        "code": "upstream",
        "message": "The account could not be deleted.",
    }
    # nothing was deleted: the account is still there with its chats and usage
    assert calls == [("user", str(user_id))]


def test_export_reads_past_the_first_thousand_rows(monkeypatch):
    chats = [{"title": str(n), "messages": []} for n in range(1003)]

    class Query:
        def __init__(self, rows):
            self.rows = rows
        def select(self, columns):
            return self
        def eq(self, column, value):
            return self
        def order(self, column):
            return self
        def range(self, first, last):
            self.rows = self.rows[first : last + 1]
            return self
        def execute(self):
            return SimpleNamespace(data=self.rows[:1000])

    class FakeClient:
        def table(self, name):
            return Query(chats if name == "conversations" else [])

    monkeypatch.setattr("app.api.account.get_supabase", lambda: FakeClient())

    from app.auth import current_user_id
    from app.api.account import router
    application = FastAPI()
    application.dependency_overrides[current_user_id] = lambda: uuid4()
    application.include_router(router)

    body = TestClient(application).get("/api/account/export").json()

    assert len(body["chats"]) == 1003
