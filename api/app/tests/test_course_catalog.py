"""수강편람: 수업시간 변환, 응답 행 변환, 검색, 시간표에 추가. (학교 서버에는 접속하지 않는다)"""
from app.databases.models import CourseCatalog, TimetableClass
from app.services.course_catalog import _encode_request, parse_schedule, rows_to_catalog
from app.services.semester import get_current_semester
from app.tests.helpers import create_event, day, submit  # noqa: F401


def test_parse_schedule_merges_continuous_slots_per_day():
    assert parse_schedule("화 1-A,화 1-B,목 1-A,목 1-B") == [
        {"day": 1, "start_time": "09:00", "end_time": "10:00"},
        {"day": 3, "start_time": "09:00", "end_time": "10:00"},
    ]


def test_parse_schedule_splits_gap_and_ignores_garbage():
    # 같은 요일에 떨어진 시간대는 두 블록, 알 수 없는 표기는 무시
    assert parse_schedule("월 1-A,월 1-B,월 6-A,??,월 99-A") == [
        {"day": 0, "start_time": "09:00", "end_time": "10:00"},
        {"day": 0, "start_time": "14:00", "end_time": "14:30"},
    ]
    assert parse_schedule("") == [] and parse_schedule(None) == []


def test_parse_schedule_reads_night_periods():
    # 14·15교시(22시·23시) — 원본 교시 표에 없어 야간 수업이 통째로 빠지던 경우
    assert parse_schedule("월 13-A,월 13-B,월 14-A,월 14-B,월 15-A,월 15-B") == [
        {"day": 0, "start_time": "21:00", "end_time": "24:00"},
    ]


def test_current_semester_keeps_last_regular_semester_during_vacation():
    from datetime import datetime

    assert get_current_semester(datetime(2026, 12, 15)) == "2026-2"
    assert get_current_semester(datetime(2027, 1, 10)) == "2026-2"   # 겨울방학: 해가 바뀌어도 그대로
    assert get_current_semester(datetime(2027, 2, 28)) == "2026-2"
    assert get_current_semester(datetime(2027, 3, 2)) == "2027-1"
    assert get_current_semester(datetime(2027, 7, 20)) == "2027-1"   # 여름방학
    assert get_current_semester(datetime(2027, 9, 1)) == "2027-2"


def test_rows_to_catalog_maps_fields_and_drops_duplicates_and_untimed():
    row = {
        "SBJCT_NM": "웹서비스설계", "SBJCT_CD": "0000100001", "DVCLS_NO": 2, "STAFFNM": "홍길동",
        "DOW_HR_CN": "월 6-A,월 6-B,수 8-A,수 8-B", "DONG_RMNM_CN": "전주:공과대학 8호관 205 ",
        "ESTBL_PNT": 3, "MNG_SCSBJT_CDNM": "컴퓨터인공지능학부", "PRM_NMPR_CNT": 40, "TLSN_RCNT": "38",
    }
    untimed = {"SBJCT_NM": "원격강좌", "SBJCT_CD": "0000100002", "DVCLS_NO": 1, "DOW_HR_CN": None}
    result = rows_to_catalog([row, dict(row), untimed])  # 같은 강좌가 두 번 와도 한 번만

    assert [(r["day"], r["start_time"], r["end_time"]) for r in result] == [(0, "14:00", "15:00"), (2, "16:00", "17:00")]
    assert result[0]["class_div"] == "2" and result[0]["credits"] == 3 and result[0]["enrolled"] == 38
    assert result[0]["location"] == "전주:공과대학 8호관 205"


def test_request_is_encoded_in_the_form_layout_the_site_expects():
    body = _encode_request({"strYrsa": "2026", "strCertDivCd": "1"}).decode()
    assert "%40d1%23strYrsa=2026" in body and "%40d1%23strCertDivCd=1" in body
    assert body.endswith("%40d%23=%40d1%23&%40d1%23=dmReqKey&%40d1%23tp=dm")


def _seed_catalog(db):
    semester = get_current_semester()
    common = dict(semester=semester, name="웹서비스설계", professor="홍길동", subject_code="W100", dept_name="컴퓨터인공지능학부")
    db.add_all([
        CourseCatalog(**common, class_div="1", day=0, start_time="14:00", end_time="15:00"),
        CourseCatalog(**common, class_div="1", day=2, start_time="16:00", end_time="17:00"),
        CourseCatalog(**common, class_div="2", day=1, start_time="09:00", end_time="12:00"),
        CourseCatalog(semester=semester, name="운영체제", professor="김교수", subject_code="O200", class_div="1",
                      day=3, start_time="10:00", end_time="11:30"),
        CourseCatalog(semester="1999-1", name="웹서비스설계(옛 학기)", subject_code="OLD", class_div="1",
                      day=0, start_time="09:00", end_time="10:00"),
    ])
    db.commit()


def test_search_groups_rows_by_course_and_uses_current_semester(db, member_client):
    _seed_catalog(db)
    res = member_client.get("/timetable/catalog/courses", params={"q": "웹서비스"})
    assert res.status_code == 200
    courses = res.json()
    assert [(c["subject_code"], c["class_div"], len(c["blocks"])) for c in courses] == [("W100", "1", 2), ("W100", "2", 1)]

    assert [c["name"] for c in member_client.get("/timetable/catalog/courses", params={"q": "김교수"}).json()] == ["운영체제"]
    assert member_client.get("/timetable/catalog/courses", params={"q": "웹"}).status_code == 422  # 2자 미만


def test_search_requires_login(db, anon_client):
    assert anon_client.get("/timetable/catalog/courses", params={"q": "웹서비스"}).status_code == 401


def test_add_from_catalog_adds_all_blocks_once(db, member_client):
    _seed_catalog(db)
    body = {"subject_code": "W100", "class_div": "1"}

    first = member_client.post("/timetable/classes/from-catalog", json=body)
    assert first.status_code == 201
    assert [(c["day"], c["start_time"]) for c in first.json()] == [(0, "14:00"), (2, "16:00")]

    # 같은 강좌를 다시 추가하면 거절되고 수업이 늘지 않는다
    second = member_client.post("/timetable/classes/from-catalog", json=body)
    assert second.status_code == 409
    assert db.query(TimetableClass).count() == 2

    # 다른 분반은 별개 강좌
    assert member_client.post("/timetable/classes/from-catalog", json={"subject_code": "W100", "class_div": "2"}).status_code == 201
    assert len(member_client.get("/timetable").json()["classes"]) == 3


def test_add_from_catalog_unknown_course(db, member_client):
    _seed_catalog(db)
    res = member_client.post("/timetable/classes/from-catalog", json={"subject_code": "NOPE", "class_div": "1"})
    assert res.status_code == 404
    assert db.query(TimetableClass).count() == 0


def test_catalog_course_flows_into_event_unavailability(db, member_client):
    """수강편람 → 내 시간표 → 일정의 불가 시간까지 이어지는지 확인한다."""
    from datetime import datetime

    semester = get_current_semester()
    weekday = datetime.strptime(day(1), "%Y-%m-%d").weekday()
    db.add(CourseCatalog(semester=semester, name="내일수업", subject_code="T1", class_div="1",
                         day=weekday, start_time="13:00", end_time="14:00"))
    db.commit()

    member_client.post("/timetable/classes/from-catalog", json={"subject_code": "T1", "class_div": "1"})
    eid = create_event(member_client, dates=[day(1)])
    res = member_client.post(f"/chinba/events/{eid}/import-timetable")
    assert res.status_code == 200 and res.json()["imported_count"] == 2  # 13:00, 13:30
