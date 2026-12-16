"""
핵심 업무 흐름: 모집중 → 확정 → 완료 / 취소 / 만료.

안내문의 검증 상황 다섯 가지를 모두 다룬다.
  정상 처리 / 인증·권한 위반 / 입력·상태 오류 / 중복 요청 / 처리 도중 오류
"""
import json

import pytest

from app.databases.models import ChinbaAttendance, ChinbaEvent, ChinbaParticipant
from app.services import event_rules as rules
from app.tests.conftest import client_for
from app.tests.helpers import confirm, create_event, day, slot, submit


@pytest.fixture
def event_id(captain_client, member_client):
    """팀장이 만든 개인 일정. 팀장은 내일 09:00~10:00 불가, 팀원은 불가 시간 없음으로 제출."""
    eid = create_event(captain_client)
    assert member_client.post(f"/chinba/events/{eid}/join").status_code == 200
    assert submit(captain_client, eid, [slot(1, "09:00"), slot(1, "09:30")]).status_code == 200
    assert submit(member_client, eid, []).status_code == 200
    return eid


def _status(db, eid):
    db.expire_all()
    return db.query(ChinbaEvent).filter(ChinbaEvent.event_id == eid).one().status


# ---------- 정상 처리 ----------

def test_confirm_saves_time_and_attendance_snapshot(db, captain_client, event_id, user_captain, user_member):
    res = confirm(captain_client, event_id, slot(1, "09:00"), slot(1, "11:00"))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "confirmed"
    assert body["confirmed_start"] == slot(1, "09:00")
    assert body["confirmed_end"] == slot(1, "11:00")

    # 참여자마다 한 행: 팀장은 09:00 불가라 False, 팀원은 True
    attend = {a["user_id"]: a["can_attend"] for a in body["attendances"]}
    assert attend == {user_captain.id: False, user_member.id: True}

    # 새로 조회해도 같은 결과 (DB 에 저장됨)
    again = captain_client.get(f"/chinba/events/{event_id}").json()
    assert again["status"] == "confirmed" and len(again["attendances"]) == 2


def test_full_flow_confirm_then_complete(db, captain_client, event_id):
    assert confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00")).status_code == 200
    res = captain_client.patch(f"/chinba/events/{event_id}/complete")
    assert res.status_code == 200
    assert _status(db, event_id) == "completed"


def test_confirm_until_midnight_allowed(captain_client, event_id):
    """끝 시각 24:00(다음 날 00:00)까지 확정할 수 있다."""
    res = confirm(captain_client, event_id, slot(1, "22:00"), slot(2, "00:00"))
    assert res.status_code == 200, res.text


def test_not_submitted_participant_recorded_as_unknown(db, captain_client, outsider_client, event_id, user_outsider):
    outsider_client.post(f"/chinba/events/{event_id}/join")  # 참여만 하고 제출하지 않음
    confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00"))
    row = db.query(ChinbaAttendance).filter(ChinbaAttendance.user_id == user_outsider.id).one()
    assert row.can_attend is None


# ---------- 인증·권한 위반 ----------

def test_participant_cannot_confirm_complete_or_cancel(db, captain_client, member_client, event_id):
    assert confirm(member_client, event_id, slot(1, "13:00"), slot(1, "14:00")).status_code == 403
    assert member_client.post(f"/chinba/events/{event_id}/cancel").status_code == 403
    assert _status(db, event_id) == "active"

    confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00"))
    assert member_client.patch(f"/chinba/events/{event_id}/complete").status_code == 403
    assert _status(db, event_id) == "confirmed"


def test_anonymous_cannot_confirm(db, anon_client, event_id):
    assert confirm(anon_client, event_id, slot(1, "13:00"), slot(1, "14:00")).status_code == 401
    assert _status(db, event_id) == "active"


def test_team_event_manager_can_confirm_but_member_cannot(
    db, captain_client, executive_client, member_client, team_with_members
):
    """팀 일정은 만든 사람이 아니어도 운영진 이상이면 확정할 수 있다. 일반 멤버는 못 한다."""
    res = captain_client.post(
        f"/chinba/teams/{team_with_members.id}/events", json={"title": "정기 회의", "dates": [day(1)]}
    )
    eid = res.json()["event_id"]
    submit(member_client, eid, [])

    assert confirm(member_client, eid, slot(1, "13:00"), slot(1, "14:00")).status_code == 403
    assert confirm(executive_client, eid, slot(1, "13:00"), slot(1, "14:00")).status_code == 200
    assert _status(db, eid) == "confirmed"


# ---------- 입력·상태 오류 ----------

@pytest.mark.parametrize(
    "start,end",
    [
        (slot(5, "13:00"), slot(5, "14:00")),   # 후보 날짜가 아님
        (slot(1, "07:00"), slot(1, "09:00")),   # 시간 범위(08~24시) 밖
        (slot(1, "13:10"), slot(1, "14:00")),   # 30분 단위 아님
        (slot(1, "14:00"), slot(1, "13:00")),   # 끝 <= 시작
        (slot(1, "13:00"), slot(1, "13:00")),   # 길이 0
        (slot(1, "13:00"), slot(2, "14:00")),   # 하루를 넘음
        ("내일 한시", slot(1, "14:00")),          # 형식 오류
    ],
)
def test_confirm_invalid_time_rejected(db, captain_client, event_id, start, end):
    res = confirm(captain_client, event_id, start, end)
    assert res.status_code == 400, res.text
    assert res.json()["detail"]
    assert _status(db, event_id) == "active"
    assert db.query(ChinbaAttendance).count() == 0


def test_confirm_requires_at_least_one_submission(db, captain_client):
    eid = create_event(captain_client)  # 아무도 제출하지 않음
    res = confirm(captain_client, eid, slot(1, "13:00"), slot(1, "14:00"))
    assert res.status_code == 409
    assert _status(db, eid) == "active"


def test_complete_requires_confirmed(db, captain_client, event_id):
    """모집중인 일정은 확정을 건너뛰고 완료할 수 없다."""
    res = captain_client.patch(f"/chinba/events/{event_id}/complete")
    assert res.status_code == 409
    assert _status(db, event_id) == "active"


def test_unavailability_locked_after_confirm(db, captain_client, member_client, event_id):
    confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00"))
    res = submit(member_client, event_id, [slot(1, "13:00")])
    assert res.status_code == 409
    # 확정 당시 기록은 그대로
    assert all(a.can_attend is not None for a in db.query(ChinbaAttendance).all())
    assert member_client.get(f"/chinba/events/{event_id}/my-participation").json()["unavailable_slots"] == []


@pytest.mark.parametrize("terminal", ["completed", "cancelled", "expired"])
def test_terminal_states_reject_every_change(db, captain_client, member_client, event_id, terminal):
    """종료 상태(완료·취소·만료)에서는 어떤 변경도 거절하고 데이터가 그대로다."""
    event = db.query(ChinbaEvent).filter(ChinbaEvent.event_id == event_id).one()
    event.status = terminal
    db.commit()

    assert confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00")).status_code == 409
    assert captain_client.patch(f"/chinba/events/{event_id}/complete").status_code == 409
    assert captain_client.post(f"/chinba/events/{event_id}/cancel").status_code == 409
    assert submit(member_client, event_id, [slot(1, "10:00")]).status_code == 409
    assert _status(db, event_id) == terminal
    assert db.query(ChinbaAttendance).count() == 0


def test_cancel_from_active_and_from_confirmed(db, captain_client, event_id):
    assert captain_client.post(f"/chinba/events/{event_id}/cancel").status_code == 200
    assert _status(db, event_id) == "cancelled"

    eid2 = create_event(captain_client)
    submit(captain_client, eid2, [])
    confirm(captain_client, eid2, slot(1, "13:00"), slot(1, "14:00"))
    assert captain_client.post(f"/chinba/events/{eid2}/cancel").status_code == 200
    assert _status(db, eid2) == "cancelled"


def test_past_event_expires_and_cannot_be_confirmed(db, captain_client, user_captain):
    """후보 날짜가 모두 지난 모집중 일정은 조회·변경 시점에 만료로 바뀐다."""
    db.add(ChinbaEvent(
        event_id="pastevent", creator_id=user_captain.id, title="지난 모임",
        dates=json.dumps([day(-3), day(-2)]), start_hour=8, end_hour=24, status="active",
    ))
    db.add(ChinbaParticipant(event_id="pastevent", user_id=user_captain.id, has_submitted=True))
    db.commit()

    res = confirm(captain_client, "pastevent", slot(-2, "13:00"), slot(-2, "14:00"))
    assert res.status_code == 409
    assert _status(db, "pastevent") == "expired"


def test_transition_table_matches_design():
    """상태전이표 자체를 고정한다 — 설계와 코드가 어긋나면 여기서 잡힌다."""
    assert rules.ALLOWED_TRANSITIONS == {
        "active": {"confirmed", "cancelled", "expired"},
        "confirmed": {"completed", "cancelled"},
        "completed": set(),
        "cancelled": set(),
        "expired": set(),
    }


# ---------- 중복 요청 ----------

def test_confirm_twice_second_rejected_no_duplicate_rows(db, captain_client, event_id):
    first = confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00"))
    second = confirm(captain_client, event_id, slot(1, "15:00"), slot(1, "16:00"))
    assert first.status_code == 200
    assert second.status_code == 409

    db.expire_all()
    event = db.query(ChinbaEvent).filter(ChinbaEvent.event_id == event_id).one()
    assert event.confirmed_start.strftime("%H:%M") == "13:00"  # 첫 확정이 유지됨
    assert db.query(ChinbaAttendance).filter(ChinbaAttendance.event_id == event_id).count() == 2


def test_confirm_race_blocked_by_conditional_update(db, captain_client, event_id, monkeypatch):
    """
    두 요청이 동시에 상태 검사를 통과한 상황을 재현한다(검사 함수를 무력화).
    그래도 '모집중일 때만' 바뀌는 조건부 UPDATE 가 두 번째 요청을 막는다.
    """
    assert confirm(captain_client, event_id, slot(1, "13:00"), slot(1, "14:00")).status_code == 200
    monkeypatch.setattr(rules, "require_transition", lambda event, target: None)

    res = confirm(captain_client, event_id, slot(1, "15:00"), slot(1, "16:00"))
    assert res.status_code == 409
    assert db.query(ChinbaAttendance).filter(ChinbaAttendance.event_id == event_id).count() == 2


def test_cancel_twice_second_rejected(db, captain_client, event_id):
    assert captain_client.post(f"/chinba/events/{event_id}/cancel").status_code == 200
    assert captain_client.post(f"/chinba/events/{event_id}/cancel").status_code == 409


# ---------- 처리 도중 오류 (트랜잭션) ----------

def test_confirm_rolls_back_when_snapshot_fails(db, user_captain, event_id, monkeypatch):
    """
    확정은 '상태 변경'과 '참석 스냅샷 저장'을 함께 한다.
    스냅샷 저장이 중간에 실패하면 상태 변경도 되돌아가야 한다.
    """
    def broken_snapshot(db_, event, start, end):
        db_.add(ChinbaAttendance(event_id=event.event_id, user_id=user_captain.id, can_attend=True))
        db_.flush()  # 한 행은 이미 DB 로 나간 상태에서
        raise RuntimeError("저장 중 장애")

    monkeypatch.setattr("app.routers.chinba._snapshot_attendance", broken_snapshot)
    client = client_for(user_captain, raise_server_exceptions=False)

    res = confirm(client, event_id, slot(1, "13:00"), slot(1, "14:00"))
    assert res.status_code == 500
    assert "저장되지 않았습니다" in res.json()["detail"]

    db.expire_all()
    event = db.query(ChinbaEvent).filter(ChinbaEvent.event_id == event_id).one()
    assert event.status == "active"            # 상태 변경이 되돌아감
    assert event.confirmed_start is None
    assert db.query(ChinbaAttendance).count() == 0  # 일부만 저장된 행도 없음

    # 장애가 사라지면 같은 요청이 정상 처리된다
    monkeypatch.undo()
    assert confirm(client, event_id, slot(1, "13:00"), slot(1, "14:00")).status_code == 200
