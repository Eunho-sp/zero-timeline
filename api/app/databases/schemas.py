"""
요청·응답 스키마.

Chinba*/Team*/Timetable* 는 알리미 app/databases/schemas.py 에서 가져와 범위 밖 필드를 제거했다.
Auth*/EventConfirm* 등은 새로 작성했다.
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ChinbaEventCreate(BaseModel):
    """이벤트 생성 요청"""
    title: str = Field(..., min_length=1, max_length=100, description="모임 이름")
    dates: List[str] = Field(..., min_length=1, description="선택 날짜들 (YYYY-MM-DD)")


class ChinbaEventUpdate(BaseModel):
    """이벤트 수정 요청 — 제목만 바꿀 수 있다"""
    title: str = Field(..., min_length=1, max_length=100, description="모임 이름")


class ChinbaEventCreateResponse(BaseModel):
    """이벤트 생성 응답"""
    event_id: str


class ChinbaParticipantInfo(BaseModel):
    """참가자 정보"""
    user_id: int
    nickname: Optional[str] = None
    has_submitted: bool = False


class ChinbaHeatmapSlot(BaseModel):
    """히트맵 슬롯"""
    dt: str  # ISO 8601 datetime string
    unavailable_count: int
    unavailable_members: List[str]


class ChinbaRecommendedTime(BaseModel):
    """추천 시간"""
    date: str
    start_time: str
    end_time: str
    available_count: int
    all_available: bool


class ChinbaEventDetailResponse(BaseModel):
    """이벤트 상세 응답"""
    event_id: str
    title: str
    dates: List[str]
    start_hour: int
    end_hour: int
    status: str
    creator_id: int
    creator_nickname: Optional[str] = None
    participants: List[ChinbaParticipantInfo]
    heatmap: List[ChinbaHeatmapSlot]
    recommended_times: List[ChinbaRecommendedTime]
    created_at: datetime
    # 팀(동아리) 일정 여부 — 개인 친바는 team_id가 None
    team_id: Optional[int] = None
    team_name: Optional[str] = None
    # False면 팀 일정인데 아직 동아리 멤버가 아니라는 뜻 —
    # participants/heatmap/recommended_times는 비어 있고, 프론트는 가입 확인 화면을 띄운다
    is_team_member: bool = True
    # --- 신규: 확정 흐름 ---
    is_participant: bool = False          # 내가 참여자인지 (조회만으로는 참여하지 않는다)
    can_manage: bool = False              # 내가 확정·완료·취소할 수 있는지
    confirmed_start: Optional[datetime] = None
    confirmed_end: Optional[datetime] = None
    attendances: List["ChinbaAttendanceInfo"] = []


class ChinbaEventTeamJoinResponse(BaseModel):
    """팀 일정 링크로 동아리 가입 응답"""
    team_id: int
    team_name: str
    my_role: str
    already_member: bool
    message: str


class ChinbaMyParticipation(BaseModel):
    """내 참여 상태"""
    has_submitted: bool
    unavailable_slots: List[str]


class ChinbaParticipantUnavailability(BaseModel):
    """특정 참여자의 불가능 시간 — 전체 일정에서 참여자 클릭 시 개인 일정 강조용"""
    user_id: int
    nickname: Optional[str] = None
    has_submitted: bool
    unavailable_slots: List[str]


class ChinbaUnavailabilityUpdate(BaseModel):
    """불가능 시간 수정 요청"""
    unavailable_slots: List[str] = Field(..., description="불가능한 시간 슬롯 (ISO 8601)")


class ChinbaEventListItem(BaseModel):
    """이벤트 이력 목록 항목"""
    event_id: str
    title: str
    dates: List[str]
    status: str
    # 동아리 일정이면 팀 id, 개인(동아리 없이 잡은) 일정이면 None — 프론트가 이걸로 구분한다
    team_id: Optional[int] = None
    creator_id: int
    creator_nickname: Optional[str] = None
    participant_count: int
    submitted_count: int
    my_submitted: bool
    confirmed_start: Optional[datetime] = None
    confirmed_end: Optional[datetime] = None
    created_at: datetime


class TimetableClassBase(BaseModel):
    name: str
    professor: Optional[str] = None
    location: Optional[str] = None
    day: int = Field(..., ge=0, le=6, description="0=월 ~ 6=일")
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")


class TimetableClassResponse(TimetableClassBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


class TimetableClassUpdate(BaseModel):
    name: Optional[str] = None
    professor: Optional[str] = None
    location: Optional[str] = None
    day: Optional[int] = Field(default=None, ge=0, le=6, description="0=월 ~ 6=일")
    start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")


class TimetableResponse(BaseModel):
    id: int
    user_id: int
    semester: str
    classes: List[TimetableClassResponse]
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CourseCatalogItem(BaseModel):
    """수강편람 단건 응답"""
    id: int
    semester: str
    name: str
    credits: Optional[int] = None
    professor: Optional[str] = None
    location: Optional[str] = None
    schedule_raw: Optional[str] = None
    day: int
    start_time: str
    end_time: str
    subject_code: Optional[str] = None
    class_div: Optional[str] = None
    course_type: Optional[str] = None
    grade_type: Optional[str] = None
    dept_name: Optional[str] = None
    lecture_type: Optional[str] = None
    language: Optional[str] = None
    capacity: Optional[int] = None
    enrolled: Optional[int] = None
    hours: Optional[int] = None
    target: Optional[str] = None
    field_area: Optional[str] = None
    field_detail: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ClassDetailResponse(BaseModel):
    """수업 블록 클릭 시 상세 정보 응답"""
    # 기본 수업 정보 (TimetableClass 기반)
    class_id: int
    name: str
    professor: Optional[str] = None
    location: Optional[str] = None
    day: int
    start_time: str
    end_time: str
    # 수강편람 추가 정보 (매칭 성공 시)
    credits: Optional[int] = None
    course_type: Optional[str] = None
    class_div: Optional[str] = None
    grade_type: Optional[str] = None
    dept_name: Optional[str] = None
    subject_code: Optional[str] = None
    lecture_type: Optional[str] = None
    language: Optional[str] = None
    capacity: Optional[int] = None
    enrolled: Optional[int] = None
    hours: Optional[int] = None
    target: Optional[str] = None
    field_area: Optional[str] = None
    field_detail: Optional[str] = None


class TeamCreate(BaseModel):
    """팀 생성 요청"""
    name: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = Field(None, max_length=200)
    category: Optional[str] = None


class TeamResponse(BaseModel):
    """팀 생성 응답"""
    id: int
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    invite_code: Optional[str] = None
    member_count: int
    my_role: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TeamListItem(BaseModel):
    """팀 목록 항목"""
    id: int
    name: str
    category: Optional[str] = None
    member_count: int
    my_role: str
    status: str
    created_at: datetime


class TeamListResponse(BaseModel):
    """팀 목록 응답"""
    teams: List[TeamListItem]


class TeamDetailResponse(BaseModel):
    """팀 상세 응답"""
    id: int
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    member_count: int
    my_role: str
    invite_code: Optional[str] = None
    status: str
    created_at: datetime


class TeamUpdate(BaseModel):
    """팀 정보 수정 요청"""
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = Field(None, max_length=200)
    category: Optional[str] = None


class TeamMemberResponse(BaseModel):
    """팀 멤버 응답"""
    id: int
    user_id: int
    nickname: Optional[str] = None
    profile_image: Optional[str] = None  # 원본 화면 호환용 — 이 서비스에는 없는 기능이라 항상 기본값
    role: str
    joined_at: datetime


class TeamMemberListResponse(BaseModel):
    """팀 멤버 목록 응답"""
    members: List[TeamMemberResponse]
    total: int


class RoleChangeRequest(BaseModel):
    """역할 변경 요청"""
    role: str = Field(..., pattern="^(vice_captain|executive|member)$")


class CaptainTransferRequest(BaseModel):
    """팀장 위임 요청"""
    new_captain_member_id: int


class JoinTeamRequest(BaseModel):
    """팀 가입 요청"""
    invite_code: str = Field(..., min_length=1)


class JoinTeamResponse(BaseModel):
    """팀 가입 응답"""
    team_id: int
    team_name: str
    my_role: str
    message: str


class InvitationResponse(BaseModel):
    """초대 링크 응답"""
    invite_code: str
    is_active: bool
    created_at: datetime
    expires_at: Optional[datetime] = None


class TeamEventCreate(BaseModel):
    """팀 친바 생성 요청"""
    title: str = Field(..., min_length=1)
    dates: List[str]


class TeamEventResponse(BaseModel):
    """팀 친바 생성 응답"""
    event_id: str
    title: str
    team_id: int
    participant_count: int
    created_at: datetime


class TeamEventListItem(BaseModel):
    """팀 친바 목록 항목"""
    event_id: str
    title: str
    dates: List[str]
    status: str
    team_id: Optional[int] = None
    total_participants: int
    submitted_count: int
    confirmed_start: Optional[datetime] = None
    confirmed_end: Optional[datetime] = None
    created_at: datetime


class TeamEventListResponse(BaseModel):
    """팀 친바 목록 응답"""
    events: List[TeamEventListItem]
    total: int


class TimetableEntry(BaseModel):
    """팀원 시간표 항목"""
    user_id: int
    nickname: Optional[str] = None
    semester: str
    classes: List[dict] = []


class TeamTimetablesResponse(BaseModel):
    """팀원 시간표 목록 응답"""
    timetables: List[TimetableEntry]


# ==================== 신규 작성 ====================


class ChinbaAttendanceInfo(BaseModel):
    """확정 시점의 참석 가능 여부 (None = 불가 시간 미제출)"""
    user_id: int
    nickname: Optional[str] = None
    can_attend: Optional[bool] = None


class ChinbaEventConfirm(BaseModel):
    """일정 확정 요청 — 확정할 시간 구간 (ISO 8601, 30분 단위)"""
    start: str
    end: str


class ChinbaEventJoinResponse(BaseModel):
    already_joined: bool
    message: str


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72, description="8자 이상")
    nickname: str = Field(..., min_length=1, max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)


class UserResponse(BaseModel):
    id: int
    email: str
    nickname: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class NicknameUpdate(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=20)


ChinbaEventDetailResponse.model_rebuild()


class CatalogBlock(BaseModel):
    """수강편람 강좌의 요일별 수업 시간"""
    day: int
    start_time: str
    end_time: str
    location: Optional[str] = None


class CatalogCourse(BaseModel):
    """수강편람 강좌 한 개 (과목코드 + 분반). 요일별 시간은 blocks 에 모았다."""
    subject_code: str
    class_div: str
    name: str
    professor: Optional[str] = None
    dept_name: Optional[str] = None
    credits: Optional[int] = None
    course_type: Optional[str] = None
    blocks: List[CatalogBlock]


class CatalogAddRequest(BaseModel):
    """수강편람 강좌를 내 시간표에 추가"""
    subject_code: str = Field(..., min_length=1, max_length=30)
    class_div: str = Field(..., min_length=1, max_length=10)
