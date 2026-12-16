"""
화면이 기대하는 응답 형식을 지키는지 확인한다.

이 서비스에 없는 기능(구독·조·해시태그)의 필드는 응답에 넣지 않는다.
"""
from app.databases.models import TimetableClass, UserTimetable
from app.tests.helpers import create_event, day, submit


def test_team_stats_is_public_and_counts_active_teams(db, anon_client, team):
    assert anon_client.get("/stats/teams").json()["total_teams"] == 1
    team.status = "archived"
    db.commit()
    assert anon_client.get("/stats/teams").json()["total_teams"] == 0


def test_team_responses_have_no_removed_feature_fields(db, captain_client, team_with_members):
    item = captain_client.get("/chinba/teams").json()["teams"][0]
    assert "is_paid" not in item

    detail = captain_client.get(f"/chinba/teams/{team_with_members.id}").json()
    assert not {"is_paid", "trial_used", "subscription", "my_group"} & detail.keys()

    member = captain_client.get(f"/chinba/teams/{team_with_members.id}/members").json()["members"][0]
    assert member["profile_image"] is None and "group" not in member


def test_team_event_create_and_list_for_screen(db, captain_client, team_with_members):
    url = f"/chinba/teams/{team_with_members.id}/events"
    created = captain_client.post(url, json={"title": "회의", "dates": [day(1)]})
    assert created.status_code == 201

    listed = captain_client.get(url, params={"event_status": "active"}).json()["events"][0]
    assert listed["team_id"] == team_with_members.id
    assert not {"target_groups", "category"} & listed.keys()


def test_team_event_detail_for_response_panel(db, captain_client, member_client, outsider_client, team_with_members):
    """운영 패널의 '응답 현황'이 쓰는 상세 — 멤버만 볼 수 있고 내 역할이 함께 온다."""
    url = f"/chinba/teams/{team_with_members.id}/events"
    eid = captain_client.post(url, json={"title": "회의", "dates": [day(1)]}).json()["event_id"]
    submit(member_client, eid, [])

    detail = captain_client.get(f"{url}/{eid}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["my_role"] == "captain" and body["team_id"] == team_with_members.id
    assert sorted(p["has_submitted"] for p in body["participants"]) == [False, False, True]

    assert outsider_client.get(f"{url}/{eid}").status_code == 403
    assert captain_client.get(f"{url}/nope").status_code == 404


def test_catalog_class_goes_into_the_semester_the_screen_selected(db, member_client, user_member):
    from app.databases.models import CourseCatalog
    from app.services.semester import get_current_semester

    db.add(CourseCatalog(semester=get_current_semester(), name="운영체제", subject_code="O1", class_div="1",
                         day=0, start_time="09:00", end_time="10:00"))
    db.commit()

    res = member_client.post("/timetable/classes/from-catalog", params={"semester": "2027-winter"},
                             json={"subject_code": "O1", "class_div": "1"})
    assert res.status_code == 201
    assert db.query(UserTimetable).filter(UserTimetable.user_id == user_member.id).one().semester == "2027-winter"


def test_import_timetable_falls_back_to_latest_timetable(db, member_client, user_member):
    """화면이 다른 학기에 시간표를 만들어 뒀어도(방학 등) 가장 최근 시간표로 불러온다."""
    from datetime import datetime

    timetable = UserTimetable(user_id=user_member.id, semester="2027-winter")
    db.add(timetable)
    db.flush()
    weekday = datetime.strptime(day(1), "%Y-%m-%d").weekday()
    db.add(TimetableClass(timetable_id=timetable.id, name="계절수업", day=weekday, start_time="10:00", end_time="11:00"))
    db.commit()

    eid = create_event(member_client, dates=[day(1)])
    res = member_client.post(f"/chinba/events/{eid}/import-timetable")
    assert res.status_code == 200 and res.json()["imported_count"] == 2
