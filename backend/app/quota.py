from datetime import date, datetime
from typing import Literal, TypedDict
from uuid import UUID
from zoneinfo import ZoneInfo

from app.config import get_settings

ROME = ZoneInfo("Europe/Rome")


class QuotaDecision(TypedDict):
    allowed: bool
    reason: Literal["ok", "user_daily", "global_daily"]


def rome_today(now: datetime | None = None) -> date:
    if now is None:
        moment = datetime.now(ROME)
    else:
        moment = now.astimezone(ROME)
    return moment.date()


def reserve_quota(user_id: UUID, today: date, store) -> QuotaDecision:
    """Counts the question before the model is called, in one database step."""
    settings = get_settings()
    reason = store.reserve(
        user_id, today, settings.user_daily_limit, settings.global_daily_limit
    )
    return {"allowed": reason == "ok", "reason": reason}


def release_quota(user_id: UUID, today: date, store) -> None:
    store.release(user_id, today)


class SupabaseQuotaStore:
    def __init__(self, client) -> None:
        self._client = client

    def reserve(self, user_id: UUID, today: date, user_limit: int, global_limit: int) -> str:
        params = {
            "p_user": str(user_id),
            "p_day": today.isoformat(),
            "p_user_limit": user_limit,
            "p_global_limit": global_limit,
        }
        return self._client.rpc("reserve_quota", params).execute().data

    def release(self, user_id: UUID, today: date) -> None:
        params = {"p_user": str(user_id), "p_day": today.isoformat()}
        self._client.rpc("release_quota", params).execute()
