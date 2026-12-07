from datetime import date, datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.quota import SupabaseQuotaStore, release_quota, reserve_quota, rome_today


class FakeStore:
    def __init__(self, reason: str) -> None:
        self.reason = reason
        self.calls: list[tuple] = []

    def reserve(self, user_id, day, user_limit, global_limit):
        self.calls.append(("reserve", user_id, day, user_limit, global_limit))
        return self.reason

    def release(self, user_id, day):
        self.calls.append(("release", user_id, day))


def test_rome_rolls_to_next_local_day():
    moment = datetime(2026, 1, 15, 23, 30, tzinfo=timezone.utc)
    assert rome_today(moment) == datetime(2026, 1, 16, tzinfo=ZoneInfo("Europe/Rome")).date()


def test_reservation_passes_the_configured_limits():
    user_id, day, store = uuid4(), date(2026, 1, 16), FakeStore("ok")
    assert reserve_quota(user_id, day, store) == {"allowed": True, "reason": "ok"}
    assert store.calls == [("reserve", user_id, day, 15, 40)]


def test_a_reached_limit_is_refused():
    for reason in ("user_daily", "global_daily"):
        decision = reserve_quota(uuid4(), date(2026, 1, 16), FakeStore(reason))
        assert decision == {"allowed": False, "reason": reason}


def test_release_gives_the_question_back():
    user_id, day, store = uuid4(), date(2026, 1, 16), FakeStore("ok")
    release_quota(user_id, day, store)
    assert store.calls == [("release", user_id, day)]


def test_supabase_store_calls_the_database_functions():
    calls: list[tuple] = []

    class Client:
        def rpc(self, name, params):
            calls.append((name, params))
            return type("Q", (), {"execute": lambda _self: type("R", (), {"data": "ok"})()})()

    user_id, day = uuid4(), date(2026, 1, 16)
    store = SupabaseQuotaStore(Client())
    assert store.reserve(user_id, day, 15, 40) == "ok"
    store.release(user_id, day)
    assert [name for name, _params in calls] == ["reserve_quota", "release_quota"]
    assert calls[0][1]["p_user"] == str(user_id)
    assert calls[0][1]["p_day"] == "2026-01-16"
