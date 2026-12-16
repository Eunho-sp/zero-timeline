"""
동아리(팀) 일정 라우터. Prefix: /chinba/teams/{team_id}/events

알리미 app/routers/team_events.py 에서 가져와 조(그룹)·카테고리 관련 코드를 제거했다.
확정·완료·취소는 개인 일정과 같은 API(/chinba/events/{id}/...)를 쓰고,
권한만 "생성자 또는 운영진 이상"으로 넓어진다 (services/event_rules.py).
"""
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..constants.team_roles import MANAGER_ROLES
from ..databases import get_db
from ..databases.models import (
    ChinbaEvent,
    ChinbaParticipant,
    ChinbaTeam,
    ChinbaTeamMember,
    TimetableClass,
    User,
    UserTimetable,
)
from ..databases.schemas import (
    TeamEventCreate,
    TeamEventListItem,
    TeamEventListResponse,
    TeamEventResponse,
    TeamTimetablesResponse,
    TimetableEntry,
)
from ..services import event_rules as rules
from ..services.auth import get_current_user
from .chinba import get_event_detail, new_event_id

router = APIRouter(prefix="/chinba/teams/{team_id}/events", tags=["team-events"])


def _get_team_member(db: Session, team_id: int, user_id: int) -> Optional[ChinbaTeamMember]:
    return (
        db.query(ChinbaTeamMember)
        .filter(ChinbaTeamMember.team_id == team_id, ChinbaTeamMember.user_id == user_id)
        .first()
    )


def _require_team_member(db: Session, team_id: int, user_id: int) -> ChinbaTeamMember:
    member = _get_team_member(db, team_id, user_id)
    if member is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="팀 멤버가 아닙니다")
    return member


# ---------------------------------------------------------------------------
# 1. POST — 팀 일정 생성 (운영진 이상)
# ---------------------------------------------------------------------------

@router.post("", status_code=status.HTTP_201_CREATED, response_model=TeamEventResponse)
def create_team_event(
    team_id: int,
    body: TeamEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    if not team or team.status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    member = _require_team_member(db, team_id, current_user.id)
    if member.role not in MANAGER_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="운영진 이상만 일정을 만들 수 있습니다")

    dates = rules.validate_dates(body.dates)
    title = body.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="모임 이름을 입력해주세요")

    # 이벤트와 전체 팀원 참여자 등록을 한 트랜잭션으로 저장
    event_id = new_event_id()
    new_event = ChinbaEvent(
        event_id=event_id,
        creator_id=current_user.id,
        team_id=team_id,
        title=title,
        dates=json.dumps(dates),
        start_hour=8,
        end_hour=24,
        status=rules.STATUS_ACTIVE,
    )
    db.add(new_event)
    all_members = db.query(ChinbaTeamMember).filter(ChinbaTeamMember.team_id == team_id).all()
    for tm in all_members:
        db.add(ChinbaParticipant(event_id=event_id, user_id=tm.user_id, has_submitted=False))
    db.commit()
    db.refresh(new_event)

    return TeamEventResponse(
        event_id=event_id,
        title=new_event.title,
        team_id=team_id,
        participant_count=len(all_members),
        created_at=new_event.created_at,
    )


# ---------------------------------------------------------------------------
# 2. GET — 팀 일정 목록 (멤버)
# ---------------------------------------------------------------------------

@router.get("", response_model=TeamEventListResponse)
def list_team_events(
    team_id: int,
    event_status: Optional[str] = None,
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_team_member(db, team_id, current_user.id)

    query = db.query(ChinbaEvent).filter(ChinbaEvent.team_id == team_id)
    if event_status is not None:
        query = query.filter(ChinbaEvent.status == event_status)
    else:
        # 기본: 진행 중인 일정 (모집중·확정)
        query = query.filter(ChinbaEvent.status.in_([rules.STATUS_ACTIVE, rules.STATUS_CONFIRMED]))
    events = query.order_by(ChinbaEvent.created_at.desc()).all()

    # 날짜가 모두 지난 모집중 일정은 이 시점에 만료로 전환
    if any([rules.expire_if_past(e) for e in events]):
        db.commit()
    if event_status is None:
        events = [e for e in events if e.status != rules.STATUS_EXPIRED]
    total = len(events)
    events = events[max(skip, 0): max(skip, 0) + max(min(limit, 100), 0)]

    items = []
    for event in events:
        participants = db.query(ChinbaParticipant).filter(ChinbaParticipant.event_id == event.event_id).all()
        items.append(TeamEventListItem(
            event_id=event.event_id,
            title=event.title,
            dates=json.loads(event.dates),
            status=event.status,
            team_id=team_id,
            total_participants=len(participants),
            submitted_count=sum(1 for p in participants if p.has_submitted),
            confirmed_start=event.confirmed_start,
            confirmed_end=event.confirmed_end,
            created_at=event.created_at,
        ))

    return TeamEventListResponse(events=items, total=total)


# ---------------------------------------------------------------------------
# 3. GET /{event_id} — 팀 일정 상세 (멤버). 운영 패널의 '응답 현황'이 쓴다
# ---------------------------------------------------------------------------

@router.get("/{event_id}")
def get_team_event_detail(
    team_id: int,
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = _require_team_member(db, team_id, current_user.id)
    event = db.query(ChinbaEvent).filter(ChinbaEvent.event_id == event_id, ChinbaEvent.team_id == team_id).first()
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="일정을 찾을 수 없습니다")
    # 공용 상세(/chinba/events/{id})와 같은 내용에 내 역할만 덧붙인다
    detail = get_event_detail(event_id, db, current_user).model_dump(mode="json")
    return {**detail, "my_role": member.role}


# ---------------------------------------------------------------------------
# 팀원 시간표 열람 (멤버)
# ---------------------------------------------------------------------------

timetable_router = APIRouter(prefix="/chinba/teams/{team_id}/timetables", tags=["team-timetables"])


@timetable_router.get("", response_model=TeamTimetablesResponse)
def get_team_timetables(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _require_team_member(db, team_id, current_user.id)

    team_members = db.query(ChinbaTeamMember).filter(ChinbaTeamMember.team_id == team_id).all()

    timetables = []
    for tm in team_members:
        user = db.query(User).filter(User.id == tm.user_id).first()
        user_timetable = (
            db.query(UserTimetable)
            .filter(UserTimetable.user_id == tm.user_id)
            .order_by(UserTimetable.created_at.desc())
            .first()
        )
        classes_data = []
        if user_timetable:
            classes = db.query(TimetableClass).filter(TimetableClass.timetable_id == user_timetable.id).all()
            classes_data = [
                {
                    "name": c.name,
                    "professor": c.professor,
                    "location": c.location,
                    "day": c.day,
                    "start_time": c.start_time,
                    "end_time": c.end_time,
                }
                for c in classes
            ]
        timetables.append(TimetableEntry(
            user_id=tm.user_id,
            nickname=user.nickname if user else None,
            semester=user_timetable.semester if user_timetable else "",
            classes=classes_data,
        ))

    return TeamTimetablesResponse(timetables=timetables)
