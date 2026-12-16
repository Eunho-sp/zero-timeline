"""테스트에서 공통으로 쓰는 날짜·요청 헬퍼."""
from datetime import timedelta

from app.databases.models import get_kst_now


def day(offset: int) -> str:
    """오늘 기준 offset 일 뒤 날짜 (YYYY-MM-DD). 음수면 과거."""
    return (get_kst_now() + timedelta(days=offset)).strftime("%Y-%m-%d")


def slot(offset: int, hhmm: str) -> str:
    """offset 일 뒤의 hh:mm 슬롯 (ISO 8601)."""
    return f"{day(offset)}T{hhmm}:00"


def create_event(client, dates=None, title="스터디 모임") -> str:
    res = client.post("/chinba/events", json={"title": title, "dates": dates or [day(1), day(2)]})
    assert res.status_code == 201, res.text
    return res.json()["event_id"]


def submit(client, event_id: str, slots: list[str]):
    return client.put(f"/chinba/events/{event_id}/my-unavailability", json={"unavailable_slots": slots})


def confirm(client, event_id: str, start: str, end: str):
    return client.post(f"/chinba/events/{event_id}/confirm", json={"start": start, "end": end})
