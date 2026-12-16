"""일정 제목 수정: 만든 사람이 모집중일 때만, 제목만 바꿀 수 있다."""
import pytest

from app.databases.models import ChinbaEvent
from app.services import event_rules as rules
from app.tests.helpers import confirm, create_event, day, slot, submit


def _title(db, eid):
    db.expire_all()
    return db.query(ChinbaEvent).filter(ChinbaEvent.event_id == eid).one().title


def _patch(client, eid, title):
    return client.patch(f"/chinba/events/{eid}", json={"title": title})


def test_creator_can_rename_and_input_is_kept(db, captain_client, member_client):
    eid = create_event(captain_client, title="처음 제목")
    assert submit(member_client, eid, [slot(1, "09:00")]).status_code == 200

    res = _patch(captain_client, eid, "  바뀐 제목  ")
    assert res.status_code == 200, res.text
    assert res.json()["title"] == "바뀐 제목"
    assert _title(db, eid) == "바뀐 제목"

    # 제목만 바뀌고 이미 제출된 불가 시간과 후보 날짜는 그대로다
    mine = member_client.get(f"/chinba/events/{eid}/my-participation").json()
    assert mine["unavailable_slots"] == [slot(1, "09:00")]
    assert res.json()["dates"] == [day(1), day(2)]


def test_only_creator_can_rename(db, captain_client, member_client, anon_client):
    eid = create_event(captain_client, title="처음 제목")
    assert _patch(member_client, eid, "남이 바꿈").status_code == 403
    assert _patch(anon_client, eid, "익명이 바꿈").status_code == 401
    assert _title(db, eid) == "처음 제목"


@pytest.mark.parametrize("title, code", [("   ", 400), ("", 422), ("가" * 101, 422)])
def test_invalid_title_rejected(db, captain_client, title, code):
    eid = create_event(captain_client, title="처음 제목")
    assert _patch(captain_client, eid, title).status_code == code
    assert _title(db, eid) == "처음 제목"


def test_cannot_rename_after_confirm_or_cancel(db, captain_client):
    confirmed = create_event(captain_client, title="처음 제목")
    submit(captain_client, confirmed, [])
    assert confirm(captain_client, confirmed, slot(1, "09:00"), slot(1, "10:00")).status_code == 200
    cancelled = create_event(captain_client, title="처음 제목")
    assert captain_client.post(f"/chinba/events/{cancelled}/cancel").status_code == 200

    for eid in (confirmed, cancelled):
        assert _patch(captain_client, eid, "늦은 수정").status_code == 409
        assert _title(db, eid) == "처음 제목"


def test_rename_race_blocked_by_conditional_update(db, captain_client, monkeypatch):
    """상태 검사를 통과한 직후 취소된 경우에도 제목이 바뀌지 않는다."""
    eid = create_event(captain_client, title="처음 제목")
    assert captain_client.post(f"/chinba/events/{eid}/cancel").status_code == 200
    monkeypatch.setattr(rules, "require_active", lambda event: None)
    assert _patch(captain_client, eid, "늦은 수정").status_code == 409
    assert _title(db, eid) == "처음 제목"


def test_rename_unknown_event(db, captain_client):
    assert _patch(captain_client, "nope", "제목").status_code == 404
