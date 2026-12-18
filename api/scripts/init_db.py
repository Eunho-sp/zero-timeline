"""
DB 초기화 + 예시 데이터.

    python -m scripts.init_db            # 테이블 생성, 예시 데이터가 없으면 넣는다
    python -m scripts.init_db --reset    # 전부 지우고 다시 만든다

테스트 계정 비밀번호는 저장소에 두지 않고 환경변수 SEED_PASSWORD 로 받는다.
"""
import json
import os
import sys
from datetime import datetime, timedelta

from app.databases import (
    Base,
    ChinbaAttendance,
    ChinbaEvent,
    ChinbaParticipant,
    ChinbaTeam,
    ChinbaTeamInvitation,
    ChinbaTeamMember,
    ChinbaUnavailability,
    SessionLocal,
    TimetableClass,
    User,
    UserTimetable,
    engine,
)
from app.databases.models import get_kst_now
from app.services.auth import hash_password
from app.services.semester import get_current_semester

# (이메일, 닉네임, 동아리 역할)
ACCOUNTS = [
    ("captain@zerotimeline.kr", "회장 김하늘", "captain"),
    ("vice@zerotimeline.kr", "부회장 이서연", "vice_captain"),
    ("staff@zerotimeline.kr", "운영진 박지훈", "executive"),
    ("member@zerotimeline.kr", "멤버 최유진", "member"),
    ("guest@zerotimeline.kr", "비회원 정민수", None),  # 동아리에 속하지 않은 사용자
]


def day(offset: int) -> str:
    return (get_kst_now() + timedelta(days=offset)).strftime("%Y-%m-%d")


# 채점이 늦어져도 모집중 예시가 만료되지 않도록 한 달 뒤 날짜도 후보에 넣는다
LATER_DAYS = [day(30), day(31)]


def at(offset: int, hhmm: str) -> datetime:
    return datetime.strptime(f"{day(offset)} {hhmm}", "%Y-%m-%d %H:%M")


def seed(db) -> None:
    password = os.getenv("SEED_PASSWORD")
    if not password or len(password) < 8:
        sys.exit("SEED_PASSWORD 환경변수(8자 이상)가 필요합니다. 테스트 계정의 비밀번호로 쓰입니다.")
    password_hash = hash_password(password)

    users = {}
    for email, nickname, _role in ACCOUNTS:
        users[email] = User(email=email, nickname=nickname, password_hash=password_hash)
        db.add(users[email])
    db.flush()
    captain, vice, staff, member, guest = (users[a[0]] for a in ACCOUNTS)

    # 동아리 1개 + 역할별 멤버
    team = ChinbaTeam(
        name="제로원 개발 동아리", description="웹서비스설계 시연용 동아리", category="학술",
        creator_id=captain.id, invite_code="ZEROONE1", member_count=4, status="active",
    )
    db.add(team)
    db.flush()
    db.add(ChinbaTeamInvitation(team_id=team.id, invite_code="ZEROONE1", created_by=captain.id))
    for email, _nickname, role in ACCOUNTS:
        if role:
            db.add(ChinbaTeamMember(team_id=team.id, user_id=users[email].id, role=role))

    def add_event(event_id, title, creator, status, dates, team_id=None, participants=()):
        db.add(ChinbaEvent(
            event_id=event_id, creator_id=creator.id, team_id=team_id, title=title,
            dates=json.dumps(dates), start_hour=8, end_hour=24, status=status,
        ))
        rows = {}
        for user, slots in participants:
            p = ChinbaParticipant(
                event_id=event_id, user_id=user.id,
                has_submitted=slots is not None, submitted_at=get_kst_now() if slots is not None else None,
            )
            db.add(p)
            db.flush()
            for dt in slots or []:
                db.add(ChinbaUnavailability(participant_id=p.id, unavailable_dt=dt, source="manual"))
            rows[user.id] = p
        return rows

    # 1) 모집중인 동아리 일정 — 확정 시연용 (회장·운영진이 확정 가능, 멤버는 불가)
    add_event(
        "demo-team-open", "12월 정기 회의", staff, "active", [day(2), day(3), *LATER_DAYS], team.id,
        participants=[
            (captain, [at(2, "09:00"), at(2, "09:30"), at(2, "10:00")]),
            (vice, [at(2, "13:00"), at(2, "13:30")]),
            (staff, []),
            (member, None),  # 아직 제출하지 않음
        ],
    )

    # 2) 모집중인 개인 일정 — 참여·입력 시연용
    add_event(
        "demo-open", "기말 스터디", member, "active", [day(1), day(2), day(4), *LATER_DAYS],
        participants=[(member, [at(1, "10:00"), at(1, "10:30")]), (guest, None)],
    )

    # 3) 이미 확정된 일정 — 불가 시간 수정 거절, 완료 처리 시연용
    add_event(
        "demo-confirmed", "프로젝트 발표 리허설", captain, "confirmed", [day(1)], team.id,
        participants=[(captain, []), (vice, [at(1, "15:00")]), (staff, []), (member, None)],
    )
    confirmed = db.get(ChinbaEvent, "demo-confirmed")
    confirmed.confirmed_start, confirmed.confirmed_end, confirmed.confirmed_by = at(1, "15:00"), at(1, "17:00"), captain.id
    for user, can_attend in [(captain, True), (vice, False), (staff, True), (member, None)]:
        db.add(ChinbaAttendance(event_id="demo-confirmed", user_id=user.id, can_attend=can_attend))

    # 4) 취소된 일정 — 종료 상태에서는 변경할 수 없음을 보여주는 용도
    add_event("demo-cancelled", "MT 사전 모임", captain, "cancelled", [day(5)], participants=[(captain, [])])

    # 멤버의 시간표 — 시간표로 불가 시간 채우기 시연용
    timetable = UserTimetable(user_id=member.id, semester=get_current_semester())
    db.add(timetable)
    db.flush()
    for name, weekday, start, end in [
        ("웹서비스설계", 0, "13:00", "14:15"), ("웹서비스설계", 2, "13:00", "14:15"),
        ("운영체제", 1, "10:30", "11:45"), ("운영체제", 3, "10:30", "11:45"),
        ("데이터베이스", 4, "09:00", "11:45"),
    ]:
        db.add(TimetableClass(timetable_id=timetable.id, name=name, day=weekday, start_time=start, end_time=end))

    db.commit()
    print(f"예시 데이터 생성 완료: 계정 {len(ACCOUNTS)}개, 동아리 1개, 일정 4개")
    for email, nickname, role in ACCOUNTS:
        print(f"  {email:28} {nickname}  ({role or '동아리 없음'})")


def main() -> None:
    if "--reset" in sys.argv:
        Base.metadata.drop_all(bind=engine)
        print("기존 테이블 삭제")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        if db.query(User).count() > 0:
            print("이미 데이터가 있어 예시 데이터를 넣지 않았습니다. 다시 만들려면 --reset")
            return
        seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
