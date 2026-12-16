"""
일정 조율(친바) 라우터.

알리미 app/routers/chinba.py 를 바탕으로 다시 구성했다.
- 그대로 쓴 것: 히트맵·추천 계산(services/heatmap.py), 시간표 → 불가 시간 변환 로직, 내 일정 목록
- 새로 만든 것: 참여(join) 분리, 확정(confirm)·취소(cancel), 삭제 규칙
- 고친 것: 조회(GET)가 참여자를 만들던 동작 제거, 슬롯 검증, 한 트랜잭션 처리, 상태 검사

서버 검사 순서는 모든 변경 API 가 같다: 인증 → 대상 존재 → 권한 → 상태·조건 → 저장.
"""
import json
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..databases import get_db
from ..databases.models import (
    ChinbaAttendance,
    ChinbaEvent,
    ChinbaParticipant,
    ChinbaTeam,
    ChinbaTeamMember,
    ChinbaUnavailability,
    TimetableClass,
    User,
    UserTimetable,
    get_kst_now,
)
from ..databases.schemas import (
    ChinbaAttendanceInfo,
    ChinbaEventConfirm,
    ChinbaEventCreate,
    ChinbaEventCreateResponse,
    ChinbaEventDetailResponse,
    ChinbaEventJoinResponse,
    ChinbaEventListItem,
    ChinbaEventTeamJoinResponse,
    ChinbaEventUpdate,
    ChinbaMyParticipation,
    ChinbaParticipantInfo,
    ChinbaParticipantUnavailability,
    ChinbaUnavailabilityUpdate,
)
from ..services import event_rules as rules
from ..services.auth import get_current_user
from ..services.heatmap import build_heatmap, build_recommendations
from ..services.semester import get_current_semester

router = APIRouter(prefix="/chinba", tags=["chinba"])

SLOT_FORMAT = "%Y-%m-%dT%H:%M:%S"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def new_event_id() -> str:
    """공유 링크에 들어가는 추측하기 어려운 id (12자)."""
    return secrets.token_urlsafe(9)


def _get_event_or_404(db: Session, event_id: str) -> ChinbaEvent:
    event = db.query(ChinbaEvent).filter(ChinbaEvent.event_id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="일정을 찾을 수 없습니다")
    return event


def _require_access(db: Session, event: ChinbaEvent, user: User) -> None:
    if not rules.can_access_event(db, event, user):
        raise HTTPException(status_code=403, detail="동아리 가입 후 참여할 수 있습니다")


def _expire_and_save(db: Session, event: ChinbaEvent) -> None:
    """날짜가 지난 모집중 일정은 만료로 바꿔 저장해 둔다 (이후 검사가 최신 상태를 보도록)."""
    if rules.expire_if_past(event):
        db.commit()


def _find_participant(db: Session, event_id: str, user_id: int):
    return (
        db.query(ChinbaParticipant)
        .filter(ChinbaParticipant.event_id == event_id, ChinbaParticipant.user_id == user_id)
        .first()
    )


def _get_or_create_participant(db: Session, event_id: str, user_id: int) -> ChinbaParticipant:
    """참여자 행을 찾거나 만든다. flush 만 하고 커밋은 호출자가 한 번에 한다."""
    participant = _find_participant(db, event_id, user_id)
    if participant is None:
        participant = ChinbaParticipant(event_id=event_id, user_id=user_id, has_submitted=False)
        db.add(participant)
        db.flush()
    return participant


def _commit_or_conflict(db: Session) -> None:
    """커밋. 유니크 제약 위반(같은 요청이 동시에 두 번 들어온 경우)은 409 로 바꾼다."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="이미 처리된 요청입니다. 새로고침 후 다시 확인해주세요")


# ---------------------------------------------------------------------------
# 1. POST /chinba/events — 개인 일정 생성
# ---------------------------------------------------------------------------

@router.post("/events", response_model=ChinbaEventCreateResponse, status_code=201)
def create_event(
    event_data: ChinbaEventCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dates = rules.validate_dates(event_data.dates)
    title = event_data.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="모임 이름을 입력해주세요")

    event_id = new_event_id()
    # 이벤트와 생성자 참여자 행을 한 트랜잭션으로 저장
    db.add(ChinbaEvent(
        event_id=event_id,
        creator_id=current_user.id,
        title=title,
        dates=json.dumps(dates),
        start_hour=8,
        end_hour=24,
        status=rules.STATUS_ACTIVE,
    ))
    db.add(ChinbaParticipant(event_id=event_id, user_id=current_user.id, has_submitted=False))
    db.commit()
    return ChinbaEventCreateResponse(event_id=event_id)


# ---------------------------------------------------------------------------
# 2. GET /chinba/events/{event_id} — 상세 (조회만 한다. 참여자를 만들지 않는다)
# ---------------------------------------------------------------------------

@router.get("/events/{event_id}", response_model=ChinbaEventDetailResponse)
def get_event_detail(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)

    creator = db.query(User).filter(User.id == event.creator_id).first()
    base = dict(
        event_id=event.event_id,
        title=event.title,
        dates=json.loads(event.dates),
        start_hour=event.start_hour,
        end_hour=event.end_hour,
        status=event.status,
        creator_id=event.creator_id,
        creator_nickname=creator.nickname if creator else None,
        created_at=event.created_at,
        team_id=event.team_id,
        team_name=event.team.name if event.team else None,
        confirmed_start=event.confirmed_start,
        confirmed_end=event.confirmed_end,
    )

    # 팀 일정인데 아직 동아리 멤버가 아니면 명단·히트맵을 주지 않는다.
    # 프론트는 이 응답으로 "가입하고 참여할까요?" 화면을 띄운다.
    if not rules.can_access_event(db, event, current_user):
        return ChinbaEventDetailResponse(
            **base, participants=[], heatmap=[], recommended_times=[], is_team_member=False,
        )

    participants = db.query(ChinbaParticipant).filter(ChinbaParticipant.event_id == event_id).all()
    heatmap = build_heatmap(db, event, participants)
    submitted_count = sum(1 for p in participants if p.has_submitted)
    recommended = build_recommendations(heatmap, submitted_count) if submitted_count > 0 else []

    attendances = db.query(ChinbaAttendance).filter(ChinbaAttendance.event_id == event_id).all()

    return ChinbaEventDetailResponse(
        **base,
        participants=[
            ChinbaParticipantInfo(
                user_id=p.user_id,
                nickname=p.user.nickname if p.user else None,
                has_submitted=p.has_submitted,
            )
            for p in participants
        ],
        heatmap=heatmap,
        recommended_times=recommended,
        is_team_member=True,
        is_participant=any(p.user_id == current_user.id for p in participants),
        can_manage=rules.can_manage_event(db, event, current_user),
        attendances=[
            ChinbaAttendanceInfo(
                user_id=a.user_id,
                nickname=a.user.nickname if a.user else None,
                can_attend=a.can_attend,
            )
            for a in attendances
        ],
    )


# ---------------------------------------------------------------------------
# 3. POST /chinba/events/{event_id}/join — 참여 (신규: 조회와 분리)
# ---------------------------------------------------------------------------

@router.post("/events/{event_id}/join", response_model=ChinbaEventJoinResponse)
def join_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    _require_access(db, event, current_user)

    # 이미 참여 중이면 그대로 성공 — 버튼을 두 번 눌러도 행이 늘지 않는다
    if _find_participant(db, event_id, current_user.id):
        return ChinbaEventJoinResponse(already_joined=True, message="이미 참여 중인 일정입니다")

    rules.require_active(event)
    db.add(ChinbaParticipant(event_id=event_id, user_id=current_user.id, has_submitted=False))
    try:
        db.commit()
    except IntegrityError:
        # 동시에 두 번 들어온 경우: 유니크 제약이 두 번째를 막는다
        db.rollback()
        return ChinbaEventJoinResponse(already_joined=True, message="이미 참여 중인 일정입니다")
    return ChinbaEventJoinResponse(already_joined=False, message="일정에 참여했습니다")


# ---------------------------------------------------------------------------
# 4. POST /chinba/events/{event_id}/join-team — 팀 일정 링크로 동아리 가입 + 참여
# ---------------------------------------------------------------------------

@router.post("/events/{event_id}/join-team", response_model=ChinbaEventTeamJoinResponse)
def join_event_team(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    팀 일정 링크만 받은 사람이 그 동아리에 가입하고 일정에 참여한다.
    멤버 추가 · 인원 수 · 참여자 등록을 한 트랜잭션으로 처리한다.
    이미 멤버여도 200(already_member=True) — 재클릭·재진입에 안전하다.
    """
    event = _get_event_or_404(db, event_id)
    if event.team_id is None:
        raise HTTPException(status_code=400, detail="동아리 일정이 아닙니다")

    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == event.team_id).first()
    if not team or team.status != "active":
        raise HTTPException(status_code=404, detail="동아리를 찾을 수 없습니다")

    member = (
        db.query(ChinbaTeamMember)
        .filter(ChinbaTeamMember.team_id == team.id, ChinbaTeamMember.user_id == current_user.id)
        .first()
    )
    already_member = member is not None

    if not already_member:
        member = ChinbaTeamMember(team_id=team.id, user_id=current_user.id, role="member")
        db.add(member)
        team.member_count = (team.member_count or 0) + 1

    if event.status == rules.STATUS_ACTIVE:
        _get_or_create_participant(db, event_id, current_user.id)

    _commit_or_conflict(db)

    return ChinbaEventTeamJoinResponse(
        team_id=team.id,
        team_name=team.name,
        my_role=member.role,
        already_member=already_member,
        message="이미 가입한 동아리입니다" if already_member else f"{team.name}에 가입했습니다",
    )


# ---------------------------------------------------------------------------
# 5. GET /chinba/events/{event_id}/my-participation — 내 불가 시간 (조회만)
# ---------------------------------------------------------------------------

@router.get("/events/{event_id}/my-participation", response_model=ChinbaMyParticipation)
def get_my_participation(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _require_access(db, event, current_user)

    participant = _find_participant(db, event_id, current_user.id)
    if participant is None:
        return ChinbaMyParticipation(has_submitted=False, unavailable_slots=[])

    unavails = (
        db.query(ChinbaUnavailability)
        .filter(ChinbaUnavailability.participant_id == participant.id)
        .all()
    )
    return ChinbaMyParticipation(
        has_submitted=participant.has_submitted,
        unavailable_slots=[u.unavailable_dt.strftime(SLOT_FORMAT) for u in unavails],
    )


# ---------------------------------------------------------------------------
# 6. GET /chinba/events/{event_id}/participants/{user_id}/unavailability
# ---------------------------------------------------------------------------

@router.get(
    "/events/{event_id}/participants/{user_id}/unavailability",
    response_model=ChinbaParticipantUnavailability,
)
def get_participant_unavailability(
    event_id: str,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """특정 참여자의 불가 시간 — 전체 일정에서 참여자를 눌렀을 때 강조용."""
    event = _get_event_or_404(db, event_id)
    _require_access(db, event, current_user)

    participant = _find_participant(db, event_id, user_id)
    if not participant:
        raise HTTPException(status_code=404, detail="참여자를 찾을 수 없습니다")

    unavails = (
        db.query(ChinbaUnavailability)
        .filter(ChinbaUnavailability.participant_id == participant.id)
        .all()
    )
    return ChinbaParticipantUnavailability(
        user_id=user_id,
        nickname=participant.user.nickname if participant.user else None,
        has_submitted=participant.has_submitted,
        unavailable_slots=[u.unavailable_dt.strftime(SLOT_FORMAT) for u in unavails],
    )


# ---------------------------------------------------------------------------
# 7. PUT /chinba/events/{event_id}/my-unavailability — 불가 시간 저장 (전체 교체)
# ---------------------------------------------------------------------------

@router.put("/events/{event_id}/my-unavailability")
def update_my_unavailability(
    event_id: str,
    data: ChinbaUnavailabilityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    _require_access(db, event, current_user)
    rules.require_active(event)

    # 저장 전에 전부 검증한다 — 하나라도 잘못되면 아무것도 바뀌지 않는다
    slots = sorted({rules.parse_slot(event, s) for s in data.unavailable_slots})

    # 참여자 확보 → 기존 슬롯 삭제 → 새 슬롯 등록 → 제출 표시를 한 트랜잭션으로.
    # 전체 교체 방식이라 같은 요청을 여러 번 보내도 결과가 같다.
    participant = _get_or_create_participant(db, event_id, current_user.id)
    db.query(ChinbaUnavailability).filter(ChinbaUnavailability.participant_id == participant.id).delete()
    for slot_dt in slots:
        db.add(ChinbaUnavailability(participant_id=participant.id, unavailable_dt=slot_dt, source="manual"))
    participant.has_submitted = True
    participant.submitted_at = get_kst_now()
    _commit_or_conflict(db)

    return {"message": "불가능 시간이 저장되었습니다", "saved_count": len(slots)}


# ---------------------------------------------------------------------------
# 8. POST /chinba/events/{event_id}/import-timetable — 시간표로 불가 시간 채우기
# ---------------------------------------------------------------------------

@router.post("/events/{event_id}/import-timetable")
def import_timetable(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    _require_access(db, event, current_user)
    rules.require_active(event)

    timetable = (
        db.query(UserTimetable)
        .filter(UserTimetable.user_id == current_user.id, UserTimetable.semester == get_current_semester())
        .first()
    )
    if not timetable:
        # 방학에는 화면이 고른 학기와 서버의 현재 학기가 다를 수 있다 → 수업이 있는 가장 최근 시간표를 쓴다
        timetable = (
            db.query(UserTimetable)
            .join(TimetableClass, TimetableClass.timetable_id == UserTimetable.id)
            .filter(UserTimetable.user_id == current_user.id)
            .order_by(UserTimetable.updated_at.desc(), UserTimetable.id.desc())
            .first()
        )
    if not timetable:
        raise HTTPException(status_code=404, detail="시간표를 찾을 수 없습니다. MY 탭에서 시간표를 먼저 등록해주세요.")

    classes = db.query(TimetableClass).filter(TimetableClass.timetable_id == timetable.id).all()
    if not classes:
        raise HTTPException(status_code=404, detail="시간표에 수업이 없습니다")

    # 요일(0=월) → 그 요일에 해당하는 후보 날짜들
    day_map: dict[int, list[str]] = {}
    for date_str in json.loads(event.dates):
        day_map.setdefault(datetime.strptime(date_str, "%Y-%m-%d").weekday(), []).append(date_str)

    participant = _get_or_create_participant(db, event_id, current_user.id)

    # 시간표에서 온 슬롯만 지우고 다시 채운다 (직접 입력한 슬롯은 유지)
    db.query(ChinbaUnavailability).filter(
        ChinbaUnavailability.participant_id == participant.id,
        ChinbaUnavailability.source == "timetable",
    ).delete()
    taken = {
        row.unavailable_dt
        for row in db.query(ChinbaUnavailability.unavailable_dt)
        .filter(ChinbaUnavailability.participant_id == participant.id)
        .all()
    }

    # 수업 시간을 30분 슬롯으로 바꿔 불가 시간으로 등록
    event_start_min, event_end_min = event.start_hour * 60, event.end_hour * 60
    imported_count = 0
    for cls in classes:
        if cls.day not in day_map:
            continue
        start_h, start_m = map(int, cls.start_time.split(":"))
        end_h, end_m = map(int, cls.end_time.split(":"))
        start_total, end_total = start_h * 60 + start_m, end_h * 60 + end_m

        current = start_total - (start_total % 30)  # 30분 단위로 내림
        while current < end_total:
            if event_start_min <= current < event_end_min:
                for date_str in day_map[cls.day]:
                    dt = datetime.strptime(date_str, "%Y-%m-%d") + timedelta(minutes=current)
                    if dt not in taken:
                        taken.add(dt)  # 겹치는 수업이 있어도 같은 슬롯을 두 번 넣지 않는다
                        db.add(ChinbaUnavailability(participant_id=participant.id, unavailable_dt=dt, source="timetable"))
                        imported_count += 1
            current += 30

    participant.has_submitted = True
    participant.submitted_at = get_kst_now()
    _commit_or_conflict(db)

    return {"message": f"시간표에서 {imported_count}개 슬롯을 불러왔습니다", "imported_count": imported_count}


# ---------------------------------------------------------------------------
# 9. GET /chinba/my-events — 내가 참여한 일정 목록
# ---------------------------------------------------------------------------

@router.get("/my-events", response_model=list[ChinbaEventListItem])
def get_my_events(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    participations = db.query(ChinbaParticipant).filter(ChinbaParticipant.user_id == current_user.id).all()
    event_ids = [p.event_id for p in participations]
    if not event_ids:
        return []
    my_submitted_map = {p.event_id: p.has_submitted for p in participations}

    events = (
        db.query(ChinbaEvent)
        .filter(ChinbaEvent.event_id.in_(event_ids))
        .order_by(ChinbaEvent.created_at.desc())
        .all()
    )

    today = get_kst_now().strftime("%Y-%m-%d")
    result = []
    for event in events:
        # 동아리를 떠난 사람은 그 동아리의 앞으로 일정을 받지 않는다.
        # 지난 일정·개인 일정·내가 만든 일정은 기록으로 남긴다.
        candidate_dates = json.loads(event.dates)
        if (
            event.team_id is not None
            and event.creator_id != current_user.id
            and candidate_dates
            and max(candidate_dates) >= today
            and rules.get_team_role(db, event.team_id, current_user.id) is None
        ):
            continue

        rules.expire_if_past(event)

        all_participants = db.query(ChinbaParticipant).filter(ChinbaParticipant.event_id == event.event_id).all()
        creator = db.query(User).filter(User.id == event.creator_id).first()

        result.append(ChinbaEventListItem(
            event_id=event.event_id,
            title=event.title,
            dates=candidate_dates,
            status=event.status,
            team_id=event.team_id,
            creator_id=event.creator_id,
            creator_nickname=creator.nickname if creator else None,
            participant_count=len(all_participants),
            submitted_count=sum(1 for p in all_participants if p.has_submitted),
            my_submitted=my_submitted_map.get(event.event_id, False),
            confirmed_start=event.confirmed_start,
            confirmed_end=event.confirmed_end,
            created_at=event.created_at,
        ))

    db.commit()  # 만료 전환 반영
    return result


# ---------------------------------------------------------------------------
# 10. POST /chinba/events/{event_id}/confirm — 확정 (신규, 핵심 업무 흐름)
# ---------------------------------------------------------------------------

def _snapshot_attendance(db: Session, event: ChinbaEvent, start: datetime, end: datetime) -> int:
    """확정 구간에 대한 참여자별 참석 가능 여부를 기록한다. 만든 행 수를 돌려준다."""
    participants = db.query(ChinbaParticipant).filter(ChinbaParticipant.event_id == event.event_id).all()
    for p in participants:
        if not p.has_submitted:
            can_attend = None
        else:
            clash = (
                db.query(ChinbaUnavailability)
                .filter(
                    ChinbaUnavailability.participant_id == p.id,
                    ChinbaUnavailability.unavailable_dt >= start,
                    ChinbaUnavailability.unavailable_dt < end,
                )
                .first()
            )
            can_attend = clash is None
        db.add(ChinbaAttendance(event_id=event.event_id, user_id=p.user_id, can_attend=can_attend))
    return len(participants)


@router.post("/events/{event_id}/confirm", response_model=ChinbaEventDetailResponse)
def confirm_event(
    event_id: str,
    body: ChinbaEventConfirm,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    모집중인 일정을 한 시간 구간으로 확정한다.

    검사: 인증 → 권한(생성자·운영진) → 상태(모집중) → 조건(제출자 1명 이상, 구간이 후보 범위 안)
    저장: 이벤트 상태·확정 시간 + 참여자별 참석 스냅샷을 한 트랜잭션으로. 중간에 실패하면 둘 다 되돌린다.
    """
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    rules.require_manage(db, event, current_user)
    rules.require_transition(event, rules.STATUS_CONFIRMED)

    start = rules.parse_slot(event, body.start)
    end = rules.parse_slot(event, body.end, allow_end=True)
    if end <= start:
        raise HTTPException(status_code=400, detail="끝 시간이 시작 시간보다 늦어야 합니다")
    if (end - start) > timedelta(hours=event.end_hour - event.start_hour):
        raise HTTPException(status_code=400, detail="확정 구간은 하루를 넘을 수 없습니다")

    submitted = (
        db.query(ChinbaParticipant)
        .filter(ChinbaParticipant.event_id == event_id, ChinbaParticipant.has_submitted == True)  # noqa: E712
        .count()
    )
    if submitted == 0:
        raise HTTPException(status_code=409, detail="불가 시간을 제출한 참여자가 한 명 이상 있어야 확정할 수 있습니다")

    try:
        # 조건부 UPDATE: 아직 모집중일 때만 바뀐다. 같은 확정 요청이 동시에 두 번 와도
        # 한쪽만 1행을 바꾸고, 다른 쪽은 0행이라 409 로 끝난다.
        changed = (
            db.query(ChinbaEvent)
            .filter(ChinbaEvent.event_id == event_id, ChinbaEvent.status == rules.STATUS_ACTIVE)
            .update(
                {
                    ChinbaEvent.status: rules.STATUS_CONFIRMED,
                    ChinbaEvent.confirmed_start: start,
                    ChinbaEvent.confirmed_end: end,
                    ChinbaEvent.confirmed_by: current_user.id,
                    ChinbaEvent.updated_at: get_kst_now(),
                },
                synchronize_session=False,
            )
        )
        if changed != 1:
            raise HTTPException(status_code=409, detail="이미 처리된 일정입니다")
        _snapshot_attendance(db, event, start, end)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="이미 처리된 일정입니다")
    except Exception:
        # 스냅샷 저장이 실패하면 상태 변경도 함께 되돌린다
        db.rollback()
        raise

    db.expire_all()
    return get_event_detail(event_id, db, current_user)


# ---------------------------------------------------------------------------
# 11. PATCH /chinba/events/{event_id}/complete — 완료 (확정된 일정만)
# ---------------------------------------------------------------------------

@router.patch("/events/{event_id}/complete")
def complete_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    rules.require_manage(db, event, current_user)
    rules.require_transition(event, rules.STATUS_COMPLETED)

    event.status = rules.STATUS_COMPLETED
    db.commit()
    return {"message": "일정이 완료되었습니다", "status": event.status}


# ---------------------------------------------------------------------------
# 12. POST /chinba/events/{event_id}/cancel — 취소 (신규)
# ---------------------------------------------------------------------------

@router.post("/events/{event_id}/cancel")
def cancel_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    rules.require_manage(db, event, current_user)
    rules.require_transition(event, rules.STATUS_CANCELLED)

    event.status = rules.STATUS_CANCELLED
    db.commit()
    return {"message": "일정이 취소되었습니다", "status": event.status}


# ---------------------------------------------------------------------------
# 13. PATCH /chinba/events/{event_id} — 제목 수정 (신규: 만든 사람, 모집중일 때만)
# ---------------------------------------------------------------------------

@router.patch("/events/{event_id}", response_model=ChinbaEventDetailResponse)
def update_event(
    event_id: str,
    body: ChinbaEventUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    후보 날짜는 바꿀 수 없다. 이미 제출된 불가 시간이 후보 날짜를 기준으로 저장돼 있기 때문이다.
    """
    event = _get_event_or_404(db, event_id)
    _expire_and_save(db, event)
    if event.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="일정을 만든 사람만 제목을 수정할 수 있습니다")
    rules.require_active(event)

    title = body.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="모임 이름을 입력해주세요")

    # 확정과 같은 조건부 UPDATE: 검사와 저장 사이에 확정·취소되면 0행이라 409 로 끝난다
    changed = (
        db.query(ChinbaEvent)
        .filter(ChinbaEvent.event_id == event_id, ChinbaEvent.status == rules.STATUS_ACTIVE)
        .update({ChinbaEvent.title: title, ChinbaEvent.updated_at: get_kst_now()}, synchronize_session=False)
    )
    if changed != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="이미 처리된 일정입니다")
    db.commit()

    db.expire_all()
    return get_event_detail(event_id, db, current_user)


# ---------------------------------------------------------------------------
# 14. DELETE /chinba/events/{event_id} — 삭제 (다른 사람의 제출이 없을 때만)
# ---------------------------------------------------------------------------

@router.delete("/events/{event_id}")
def delete_event(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    event = _get_event_or_404(db, event_id)
    if event.creator_id != current_user.id:
        raise HTTPException(status_code=403, detail="일정을 만든 사람만 삭제할 수 있습니다")

    # 다른 참여자가 이미 시간을 입력했다면 그 기록을 지우지 않는다 → 삭제 대신 취소
    others_submitted = (
        db.query(ChinbaParticipant)
        .filter(
            ChinbaParticipant.event_id == event_id,
            ChinbaParticipant.user_id != current_user.id,
            ChinbaParticipant.has_submitted == True,  # noqa: E712
        )
        .count()
    )
    if others_submitted > 0:
        raise HTTPException(
            status_code=409,
            detail="다른 참여자가 시간을 입력한 일정은 삭제할 수 없습니다. 취소를 이용해주세요",
        )

    db.delete(event)  # 참여자·불가 시간·참석 기록은 cascade 로 함께 삭제
    db.commit()
    return {"message": "일정이 삭제되었습니다"}
