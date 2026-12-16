"""
DB 모델.

- User, ChinbaAttendance: 이 프로젝트에서 새로 작성
- 나머지: 알리미(jbnu-alarm-api-v1) app/databases/models.py 에서 가져와 범위 밖 컬럼·관계를 제거
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from .connection import Base

KST = timezone(timedelta(hours=9))


def get_kst_now() -> datetime:
    """현재 한국 시각. DB 컬럼이 timezone 없는 DateTime 이라 tzinfo 를 떼고 저장한다."""
    return datetime.now(KST).replace(tzinfo=None)


class User(Base):
    """회원. 비밀번호는 bcrypt 해시만 저장한다."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    nickname = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=get_kst_now)


class ChinbaEvent(Base):
    """
    친바 일정 조율 이벤트(방) 테이블
    """
    __tablename__ = "chinba_events"

    event_id = Column(String, primary_key=True, index=True)  # UUID for URL sharing
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    team_id = Column(Integer, ForeignKey("chinba_teams.id"), nullable=True, index=True)  # NULL=개인, 값=팀 친바
    title = Column(String, nullable=False)
    dates = Column(String, nullable=False)  # JSON array: '["2024-05-20", "2024-05-22"]'
    start_hour = Column(Integer, nullable=False, default=8)
    end_hour = Column(Integer, nullable=False, default=24)
    # active(모집중) / confirmed(확정) / completed(완료) / cancelled(취소) / expired(만료)
    # 허용되는 전이는 services/event_rules.py 한 곳에서 관리한다.
    status = Column(String, nullable=False, default="active", index=True)
    # 확정 시 채워진다 (신규)
    confirmed_start = Column(DateTime, nullable=True)
    confirmed_end = Column(DateTime, nullable=True)
    confirmed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=get_kst_now)
    updated_at = Column(DateTime, default=get_kst_now, onupdate=get_kst_now)

    # Relationships
    creator = relationship("User", foreign_keys=[creator_id])
    team = relationship("ChinbaTeam", foreign_keys=[team_id])
    participants = relationship("ChinbaParticipant", back_populates="event", cascade="all, delete-orphan")
    attendances = relationship("ChinbaAttendance", back_populates="event", cascade="all, delete-orphan")


class ChinbaAttendance(Base):
    """
    확정 시점의 참석 가능 여부 스냅샷 (신규).

    확정할 때 이벤트 상태 변경과 같은 트랜잭션으로 참여자마다 한 행씩 만든다.
    확정 뒤에는 불가 시간을 고칠 수 없으므로 이 값이 확정 당시의 기록으로 남는다.
    """
    __tablename__ = "chinba_attendances"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, ForeignKey("chinba_events.event_id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    # True=참석 가능, False=불가 시간과 겹침, None=불가 시간을 제출하지 않음
    can_attend = Column(Boolean, nullable=True)

    __table_args__ = (
        UniqueConstraint('event_id', 'user_id', name='uq_chinba_attendance'),
    )

    event = relationship("ChinbaEvent", back_populates="attendances")
    user = relationship("User")


class ChinbaParticipant(Base):
    """
    친바 참가자 테이블 (로그인 필수)
    """
    __tablename__ = "chinba_participants"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, ForeignKey("chinba_events.event_id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    has_submitted = Column(Boolean, default=False)
    submitted_at = Column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint('event_id', 'user_id', name='uq_chinba_participant'),
    )

    # Relationships
    event = relationship("ChinbaEvent", back_populates="participants")
    user = relationship("User")
    unavailabilities = relationship("ChinbaUnavailability", back_populates="participant", cascade="all, delete-orphan")


class ChinbaUnavailability(Base):
    """
    친바 참가자별 불가능한 시간 슬롯 테이블
    """
    __tablename__ = "chinba_unavailabilities"

    id = Column(Integer, primary_key=True, index=True)
    participant_id = Column(Integer, ForeignKey("chinba_participants.id", ondelete="CASCADE"), nullable=False, index=True)
    unavailable_dt = Column(DateTime, nullable=False, index=True)  # 30분 단위 슬롯
    source = Column(String, nullable=False, default="manual", server_default="manual")  # "manual" | "timetable"

    # Relationships
    participant = relationship("ChinbaParticipant", back_populates="unavailabilities")


class ChinbaTeam(Base):
    """팀/동아리 테이블"""
    __tablename__ = "chinba_teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    category = Column(String, nullable=True)
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    invite_code = Column(String, unique=True, nullable=False)
    member_count = Column(Integer, default=0)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=get_kst_now)
    updated_at = Column(DateTime, default=get_kst_now, onupdate=get_kst_now)

    __table_args__ = (
        Index('idx_chinba_teams_creator_id', 'creator_id'),
        Index('idx_chinba_teams_status', 'status'),
    )

    # Relationships
    creator = relationship("User", foreign_keys=[creator_id])
    members = relationship("ChinbaTeamMember", back_populates="team", cascade="all, delete-orphan")
    invitations = relationship("ChinbaTeamInvitation", back_populates="team", cascade="all, delete-orphan")


class ChinbaTeamMember(Base):
    """팀 멤버 테이블"""
    __tablename__ = "chinba_team_members"

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("chinba_teams.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role = Column(String, nullable=False, default="member")  # captain / vice_captain / executive / member
    joined_at = Column(DateTime, default=get_kst_now)

    __table_args__ = (
        UniqueConstraint('team_id', 'user_id', name='uq_chinba_team_member'),
        Index('idx_chinba_team_members_team_id', 'team_id'),
        Index('idx_chinba_team_members_user_id', 'user_id'),
        Index('idx_chinba_team_members_team_role', 'team_id', 'role'),
    )

    # Relationships
    team = relationship("ChinbaTeam", back_populates="members")
    user = relationship("User")


class ChinbaTeamInvitation(Base):
    """팀 초대 링크 이력 테이블"""
    __tablename__ = "chinba_team_invitations"

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("chinba_teams.id", ondelete="CASCADE"), nullable=False)
    invite_code = Column(String, unique=True, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=get_kst_now)
    expires_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index('idx_chinba_team_invitations_team_id', 'team_id'),
        Index('idx_chinba_team_invitations_invite_code', 'invite_code'),
    )

    # Relationships
    team = relationship("ChinbaTeam", back_populates="invitations")
    creator = relationship("User", foreign_keys=[created_by])


class UserTimetable(Base):
    """
    사용자 시간표 테이블
    한 유저당 한 학기에 하나의 시간표
    """
    __tablename__ = "user_timetables"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    semester = Column(String, nullable=False)         # "2026-1"
    image_url = Column(String, nullable=True)          # 원본 이미지 (Base64 or URL)
    created_at = Column(DateTime, default=get_kst_now)
    updated_at = Column(DateTime, default=get_kst_now, onupdate=get_kst_now)

    __table_args__ = (
        UniqueConstraint('user_id', 'semester', name='uq_user_timetable_semester'),
    )

    classes = relationship("TimetableClass", back_populates="timetable", cascade="all, delete-orphan")
    user = relationship("User")


class TimetableClass(Base):
    """
    시간표 수업 항목 테이블
    """
    __tablename__ = "timetable_classes"

    id = Column(Integer, primary_key=True, index=True)
    timetable_id = Column(Integer, ForeignKey("user_timetables.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)              # "운영체제"
    professor = Column(String, nullable=True)          # "김교수"
    location = Column(String, nullable=True)           # "공대7-301"
    day = Column(Integer, nullable=False)              # 0=월 ~ 6=일
    start_time = Column(String, nullable=False)        # "09:00"
    end_time = Column(String, nullable=False)          # "10:30"
    course_group_id = Column(String, nullable=True, index=True)  # 다요일 수업 그룹 식별자

    timetable = relationship("UserTimetable", back_populates="classes")


class CourseCatalog(Base):
    """
    전북대 수강편람 테이블 (OASIS 크롤링 데이터)
    한 과목이 다요일 수업이면 요일별로 별도 row 저장.
    예) 운영체제 (화/목) → row 2개
    """
    __tablename__ = "course_catalog"

    id           = Column(Integer, primary_key=True, index=True)
    semester     = Column(String, nullable=False, index=True)   # "2026-1"
    name         = Column(String, nullable=False, index=True)   # 과목명 (SBJTNM)
    credits      = Column(Integer, nullable=True)               # 학점 (PNT)
    professor    = Column(String, nullable=True)                # 담당교수 (RPSTPROFNM)
    location     = Column(String, nullable=True)                # 강의실 (VILROOMNOCTNT)
    schedule_raw = Column(String, nullable=True)                # 원본 수업시간 문자열 (DAYTMCTNT)
    day          = Column(Integer, nullable=False, index=True)  # 요일 0=월~6=일
    start_time   = Column(String, nullable=False)               # "09:00"
    end_time     = Column(String, nullable=False)               # "10:30"
    subject_code = Column(String, nullable=True)                # 과목코드 (SBJTCD)
    class_div    = Column(String, nullable=True)                # 분반 (CLSS)
    course_type  = Column(String, nullable=True)                # 이수구분 (전공필수/전공선택/교양 등)
    grade_type   = Column(String, nullable=True)                # 성적평가방식 (상대/절대)
    dept_name    = Column(String, nullable=True)                # 개설학과명
    lecture_type = Column(String, nullable=True)                # 강좌유형 (일반/원격/블렌디드)
    language     = Column(String, nullable=True)                # 강의언어 (한국어/English)
    capacity     = Column(Integer, nullable=True)               # 수강정원
    enrolled     = Column(Integer, nullable=True)               # 현재 수강인원
    hours        = Column(Integer, nullable=True)               # 시수
    target       = Column(String, nullable=True)                # 수강대상 (전체(학부)/대학원생)
    field_area   = Column(String, nullable=True)                # 교양분야 (균형교양/기초교양 등)
    field_detail = Column(String, nullable=True)                # 세부분야 (자연과과학/외국어 등)
    created_at   = Column(DateTime, default=get_kst_now)

    __table_args__ = (
        Index("idx_course_catalog_semester_name", "semester", "name"),
        Index("idx_course_catalog_semester_day", "semester", "day"),
    )
