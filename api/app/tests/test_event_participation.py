"""일정 생성·참여·불가 시간 입력·삭제 규칙, 팀 일정 접근, 시간표 연동."""
from app.databases.models import ChinbaEvent, ChinbaParticipant, ChinbaTeamMember, ChinbaUnavailability
from app.tests.helpers import create_event, day, slot, submit


# ---------- 생성 ----------

def test_create_event_registers_creator(db, captain_client, user_captain):
    eid = create_event(captain_client)
    detail = captain_client.get(f"/chinba/events/{eid}").json()
    assert detail["status"] == "active"
    assert detail["is_participant"] is True and detail["can_manage"] is True
    assert [p["user_id"] for p in detail["participants"]] == [user_captain.id]


def test_create_event_rejects_bad_dates(db, captain_client):
    post = lambda dates: captain_client.post("/chinba/events", json={"title": "모임", "dates": dates})
    assert post([day(-1)]).status_code == 400            # 과거 날짜
    assert post(["2026/12/20"]).status_code == 400       # 형식
    assert post([day(1), day(1)]).status_code == 400     # 중복
    assert post([]).status_code == 422                   # 빈 목록
    assert captain_client.post("/chinba/events", json={"title": "  ", "dates": [day(1)]}).status_code == 400
    assert db.query(ChinbaEvent).count() == 0


# ---------- 조회는 데이터를 바꾸지 않는다 ----------

def test_viewing_event_does_not_join(db, captain_client, member_client, user_member):
    eid = create_event(captain_client)
    detail = member_client.get(f"/chinba/events/{eid}")
    assert detail.status_code == 200
    assert detail.json()["is_participant"] is False
    member_client.get(f"/chinba/events/{eid}/my-participation")
    assert db.query(ChinbaParticipant).filter(ChinbaParticipant.user_id == user_member.id).count() == 0


def test_event_detail_requires_login(db, captain_client, anon_client):
    eid = create_event(captain_client)
    assert anon_client.get(f"/chinba/events/{eid}").status_code == 401


# ---------- 참여 ----------

def test_join_twice_creates_one_row(db, captain_client, member_client, user_member):
    eid = create_event(captain_client)
    first = member_client.post(f"/chinba/events/{eid}/join")
    second = member_client.post(f"/chinba/events/{eid}/join")
    assert first.json()["already_joined"] is False
    assert second.status_code == 200 and second.json()["already_joined"] is True
    assert db.query(ChinbaParticipant).filter(ChinbaParticipant.user_id == user_member.id).count() == 1


def test_join_unknown_event(db, member_client):
    assert member_client.post("/chinba/events/nope/join").status_code == 404


# ---------- 불가 시간 ----------

def test_submit_unavailability_and_heatmap(db, captain_client, member_client):
    eid = create_event(captain_client)
    assert submit(member_client, eid, [slot(1, "09:00"), slot(1, "09:30")]).status_code == 200

    detail = captain_client.get(f"/chinba/events/{eid}").json()
    by_dt = {h["dt"]: h for h in detail["heatmap"]}
    assert by_dt[slot(1, "09:00")]["unavailable_count"] == 1
    assert by_dt[slot(1, "09:00")]["unavailable_members"] == ["팀원"]
    assert by_dt[slot(1, "10:00")]["unavailable_count"] == 0
    assert detail["recommended_times"]  # 제출자가 있으면 추천 시간이 나온다


def test_submit_same_request_twice_is_idempotent(db, captain_client):
    eid = create_event(captain_client)
    slots = [slot(1, "09:00"), slot(1, "09:30"), slot(1, "09:00")]  # 요청 안의 중복도 한 번만
    submit(captain_client, eid, slots)
    submit(captain_client, eid, slots)
    assert db.query(ChinbaUnavailability).count() == 2


def test_submit_invalid_slot_changes_nothing(db, captain_client):
    """잘못된 슬롯이 하나라도 있으면 전체를 거절하고 기존 입력을 지우지 않는다."""
    eid = create_event(captain_client)
    submit(captain_client, eid, [slot(1, "09:00")])

    for bad in [slot(9, "09:00"), slot(1, "03:00"), slot(1, "09:15"), "오전 아홉시"]:
        res = submit(captain_client, eid, [slot(1, "10:00"), bad])
        assert res.status_code == 400, bad
        assert res.json()["detail"]

    saved = [u.unavailable_dt.strftime("%H:%M") for u in db.query(ChinbaUnavailability).all()]
    assert saved == ["09:00"]


def test_cannot_read_other_participant_of_inaccessible_team_event(
    db, captain_client, outsider_client, team_with_members, user_captain
):
    res = captain_client.post(f"/chinba/teams/{team_with_members.id}/events", json={"title": "회의", "dates": [day(1)]})
    eid = res.json()["event_id"]
    assert outsider_client.get(f"/chinba/events/{eid}/participants/{user_captain.id}/unavailability").status_code == 403


# ---------- 삭제 규칙 ----------

def test_delete_own_event_without_others_input(db, captain_client):
    eid = create_event(captain_client)
    submit(captain_client, eid, [slot(1, "09:00")])
    assert captain_client.delete(f"/chinba/events/{eid}").status_code == 200
    assert db.query(ChinbaEvent).count() == 0
    assert db.query(ChinbaParticipant).count() == 0      # 연결된 데이터도 함께 삭제
    assert db.query(ChinbaUnavailability).count() == 0


def test_delete_blocked_when_others_submitted_use_cancel(db, captain_client, member_client):
    eid = create_event(captain_client)
    submit(member_client, eid, [slot(1, "09:00")])

    res = captain_client.delete(f"/chinba/events/{eid}")
    assert res.status_code == 409
    assert "취소" in res.json()["detail"]
    assert db.query(ChinbaUnavailability).count() == 1   # 다른 사람의 입력이 보존됨

    assert captain_client.post(f"/chinba/events/{eid}/cancel").status_code == 200


def test_only_creator_can_delete(db, captain_client, member_client):
    eid = create_event(captain_client)
    assert member_client.delete(f"/chinba/events/{eid}").status_code == 403
    assert db.query(ChinbaEvent).count() == 1


# ---------- 팀 일정 ----------

def test_team_event_creation_requires_manager(db, member_client, executive_client, team_with_members):
    url = f"/chinba/teams/{team_with_members.id}/events"
    body = {"title": "정기 회의", "dates": [day(1)]}
    assert member_client.post(url, json=body).status_code == 403
    assert db.query(ChinbaEvent).count() == 0

    res = executive_client.post(url, json=body)
    assert res.status_code == 201
    assert res.json()["participant_count"] == 3  # 팀원 전원이 참여자로 등록


def test_team_event_hidden_from_non_member(db, captain_client, outsider_client, team_with_members):
    eid = captain_client.post(
        f"/chinba/teams/{team_with_members.id}/events", json={"title": "회의", "dates": [day(1)]}
    ).json()["event_id"]

    detail = outsider_client.get(f"/chinba/events/{eid}").json()
    assert detail["is_team_member"] is False
    assert detail["participants"] == [] and detail["heatmap"] == []   # 명단·히트맵 비공개
    assert outsider_client.post(f"/chinba/events/{eid}/join").status_code == 403
    assert submit(outsider_client, eid, []).status_code == 403
    assert outsider_client.get(f"/chinba/teams/{team_with_members.id}/events").status_code == 403


def test_join_team_via_event_link_is_atomic_and_idempotent(
    db, captain_client, outsider_client, team_with_members, user_outsider
):
    eid = captain_client.post(
        f"/chinba/teams/{team_with_members.id}/events", json={"title": "회의", "dates": [day(1)]}
    ).json()["event_id"]

    first = outsider_client.post(f"/chinba/events/{eid}/join-team")
    second = outsider_client.post(f"/chinba/events/{eid}/join-team")
    assert first.json()["already_member"] is False
    assert second.json()["already_member"] is True

    db.expire_all()
    # 멤버 행·인원 수·참여자 행이 한 번씩만 반영됨
    assert db.query(ChinbaTeamMember).filter(ChinbaTeamMember.user_id == user_outsider.id).count() == 1
    assert team_with_members.member_count == 4
    assert db.query(ChinbaParticipant).filter(ChinbaParticipant.user_id == user_outsider.id).count() == 1


def test_my_events_hides_upcoming_events_of_left_team(db, captain_client, member_client, team_with_members):
    """동아리를 떠난 사람에게는 그 동아리의 앞으로 일정이 보이지 않는다."""
    captain_client.post(f"/chinba/teams/{team_with_members.id}/events", json={"title": "회의", "dates": [day(1)]})
    assert len(member_client.get("/chinba/my-events").json()) == 1

    assert member_client.delete(f"/chinba/teams/{team_with_members.id}/members/me").status_code == 200
    assert member_client.get("/chinba/my-events").json() == []


# ---------- 시간표 연동 ----------

def _weekday(offset: int) -> int:
    from datetime import datetime
    return datetime.strptime(day(offset), "%Y-%m-%d").weekday()


def test_timetable_class_crud_and_ownership(db, captain_client, member_client):
    body = {"name": "운영체제", "day": 0, "start_time": "09:00", "end_time": "10:30"}
    created = captain_client.post("/timetable/classes", json=body)
    assert created.status_code == 200
    class_id = created.json()["id"]
    assert len(captain_client.get("/timetable").json()["classes"]) == 1   # 다시 조회해도 남아 있음

    # 남의 수업은 수정·삭제할 수 없다 (존재 여부도 알려주지 않는다)
    assert member_client.patch(f"/timetable/classes/{class_id}", json={"name": "해킹"}).status_code == 404
    assert member_client.delete(f"/timetable/classes/{class_id}").status_code == 404

    assert captain_client.patch(f"/timetable/classes/{class_id}", json={"location": "공대7-301"}).status_code == 200
    assert captain_client.post("/timetable/classes", json={**body, "start_time": "11:00", "end_time": "10:00"}).status_code == 400
    assert captain_client.delete(f"/timetable/classes/{class_id}").status_code == 200
    assert captain_client.get("/timetable").json()["classes"] == []


def test_import_timetable_fills_unavailability_and_keeps_manual(db, captain_client):
    eid = create_event(captain_client, dates=[day(1)])
    captain_client.post("/timetable/classes", json={
        "name": "운영체제", "day": _weekday(1), "start_time": "09:00", "end_time": "10:15",
    })
    submit(captain_client, eid, [slot(1, "15:00")])  # 직접 입력한 슬롯

    res = captain_client.post(f"/chinba/events/{eid}/import-timetable")
    assert res.status_code == 200
    assert res.json()["imported_count"] == 3  # 09:00, 09:30, 10:00

    # 두 번 불러와도 늘어나지 않고, 직접 입력한 슬롯은 유지된다
    captain_client.post(f"/chinba/events/{eid}/import-timetable")
    rows = db.query(ChinbaUnavailability).all()
    assert sorted((r.unavailable_dt.strftime("%H:%M"), r.source) for r in rows) == [
        ("09:00", "timetable"), ("09:30", "timetable"), ("10:00", "timetable"), ("15:00", "manual"),
    ]


def test_import_timetable_without_timetable(db, captain_client):
    eid = create_event(captain_client)
    res = captain_client.post(f"/chinba/events/{eid}/import-timetable")
    assert res.status_code == 404
    assert "시간표" in res.json()["detail"]
