"""
이벤트 업무 규칙 (신규 작성) — 상태 전이와 실행 권한을 한 곳에서 관리한다.

    active(모집중) ──confirm──▶ confirmed(확정) ──complete──▶ completed(완료)
       │   │                        │
       │   └─ 날짜 경과(자동) ─▶ expired(만료)
       └────────cancel─────────────┴──cancel──▶ cancelled(취소)

completed / cancelled / expired 는 종료 상태라 어떤 전이도 허용하지 않는다.
라우터는 상태를 직접 비교하지 않고 이 모듈의 함수만 부른다.
"""
import json
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..constants.team_roles import MANAGER_ROLES
from ..databases.models import ChinbaEvent, ChinbaTeamMember, User, get_kst_now

STATUS_ACTIVE = "active"
STATUS_CONFIRMED = "confirmed"
STATUS_COMPLETED = "completed"
STATUS_CANCELLED = "cancelled"
STATUS_EXPIRED = "expired"

STATUS_LABELS = {
    STATUS_ACTIVE: "모집중",
    STATUS_CONFIRMED: "확정",
    STATUS_COMPLETED: "완료",
    STATUS_CANCELLED: "취소",
    STATUS_EXPIRED: "만료",
}

# 현재 상태 -> 갈 수 있는 상태
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    STATUS_ACTIVE: {STATUS_CONFIRMED, STATUS_CANCELLED, STATUS_EXPIRED},
    STATUS_CONFIRMED: {STATUS_COMPLETED, STATUS_CANCELLED},
    STATUS_COMPLETED: set(),
    STATUS_CANCELLED: set(),
    STATUS_EXPIRED: set(),
}

SLOT_MINUTES = 30


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())


def require_transition(event: ChinbaEvent, target: str) -> None:
    """허용되지 않은 상태 변경이면 409."""
    if not can_transition(event.status, target):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"'{STATUS_LABELS.get(event.status, event.status)}' 상태의 일정은 "
                f"'{STATUS_LABELS[target]}'(으)로 바꿀 수 없습니다"
            ),
        )


def require_active(event: ChinbaEvent) -> None:
    """참여·불가 시간 입력처럼 모집중에만 되는 행동용. 아니면 409."""
    if event.status != STATUS_ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{STATUS_LABELS.get(event.status, event.status)}' 상태의 일정은 수정할 수 없습니다",
        )


def expire_if_past(event: ChinbaEvent) -> bool:
    """후보 날짜가 모두 지난 모집중 일정을 만료로 바꾼다. 바뀌었으면 True (커밋은 호출자가)."""
    if event.status != STATUS_ACTIVE:
        return False
    today = get_kst_now().strftime("%Y-%m-%d")
    if all(d < today for d in json.loads(event.dates)):
        event.status = STATUS_EXPIRED
        return True
    return False


def get_team_role(db: Session, team_id: int, user_id: int) -> Optional[str]:
    member = (
        db.query(ChinbaTeamMember)
        .filter(ChinbaTeamMember.team_id == team_id, ChinbaTeamMember.user_id == user_id)
        .first()
    )
    return member.role if member else None


def can_access_event(db: Session, event: ChinbaEvent, user: User) -> bool:
    """열람·참여 가능 여부. 개인 일정은 로그인한 누구나, 팀 일정은 멤버(또는 생성자)만."""
    if event.team_id is None:
        return True
    if event.creator_id == user.id:
        return True
    return get_team_role(db, event.team_id, user.id) is not None


def can_manage_event(db: Session, event: ChinbaEvent, user: User) -> bool:
    """확정·완료·취소 권한. 생성자, 그리고 팀 일정이면 운영진 이상."""
    if event.creator_id == user.id:
        return True
    if event.team_id is not None:
        return get_team_role(db, event.team_id, user.id) in MANAGER_ROLES
    return False


def require_manage(db: Session, event: ChinbaEvent, user: User) -> None:
    if not can_manage_event(db, event, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="일정을 만든 사람 또는 동아리 운영진만 할 수 있습니다",
        )


def validate_dates(dates: list[str]) -> list[str]:
    """후보 날짜 검증: 형식, 중복, 과거 날짜. 정렬해서 돌려준다."""
    today = get_kst_now().strftime("%Y-%m-%d")
    cleaned = []
    for d in dates:
        try:
            datetime.strptime(d, "%Y-%m-%d")
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail=f"잘못된 날짜 형식: {d}")
        if d < today:
            raise HTTPException(status_code=400, detail=f"지난 날짜는 선택할 수 없습니다: {d}")
        cleaned.append(d)
    if len(set(cleaned)) != len(cleaned):
        raise HTTPException(status_code=400, detail="같은 날짜를 두 번 선택할 수 없습니다")
    return sorted(cleaned)


def parse_slot(event: ChinbaEvent, value: str, *, allow_end: bool = False) -> datetime:
    """
    슬롯 시각 하나를 검증해 datetime 으로 돌려준다.

    - ISO 8601 형식
    - 이벤트 후보 날짜 중 하나
    - 30분 단위
    - 이벤트 시간 범위(start_hour ~ end_hour) 안
    allow_end=True 면 구간의 끝 시각으로 보고 end_hour 정각(다음 날 00:00 포함)까지 허용한다.
    """
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail=f"잘못된 시간 형식: {value}")
    dt = dt.replace(tzinfo=None)

    if dt.minute % SLOT_MINUTES != 0 or dt.second != 0 or dt.microsecond != 0:
        raise HTTPException(status_code=400, detail=f"30분 단위 시간이 아닙니다: {value}")

    dates = json.loads(event.dates)
    minutes = dt.hour * 60 + dt.minute
    date_str = dt.strftime("%Y-%m-%d")
    if allow_end and minutes == 0:
        # 24:00 은 다음 날 00:00 으로 표현된다
        date_str = (dt - timedelta(days=1)).strftime("%Y-%m-%d")
        minutes = 24 * 60

    if date_str not in dates:
        raise HTTPException(status_code=400, detail=f"후보 날짜가 아닙니다: {value}")

    start_min, end_min = event.start_hour * 60, event.end_hour * 60
    in_range = start_min < minutes <= end_min if allow_end else start_min <= minutes < end_min
    if not in_range:
        raise HTTPException(status_code=400, detail=f"일정의 시간 범위를 벗어났습니다: {value}")
    return dt
