"""
시간표 라우터. Prefix: /timetable

알리미 app/routers/timetable.py 에서 수업 등록·수정·삭제·조회와 수강편람 조회만 가져왔다.
스크린샷 분석(Gemini)과 관리자용 크롤링 엔드포인트는 제외했다.
수강편람(course_catalog) 데이터는 scripts/crawl_catalog.py 로 한 번 받아 넣는다. 검색·시간표 추가 API 는 신규.
"""
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..databases import CourseCatalog, TimetableClass, User, UserTimetable, get_db
from ..databases.schemas import (
    CatalogAddRequest,
    CatalogBlock,
    CatalogCourse,
    ClassDetailResponse,
    CourseCatalogItem,
    TimetableClassBase,
    TimetableClassResponse,
    TimetableClassUpdate,
    TimetableResponse,
)
from ..services.auth import get_current_user
from ..services.semester import get_current_semester

router = APIRouter(prefix="/timetable", tags=["timetable"])


def _require_time_order(start_time: str, end_time: str) -> None:
    """'HH:MM' 문자열 두 개가 올바른 시각이고 시작 < 끝인지 확인한다."""
    for value in (start_time, end_time):
        h, m = map(int, value.split(":"))
        if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m != 0):
            raise HTTPException(status_code=400, detail=f"잘못된 시각입니다: {value}")
    if start_time >= end_time:
        raise HTTPException(status_code=400, detail="끝나는 시간이 시작 시간보다 늦어야 합니다")


def _normalize_group_text(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def _class_signature(
    name: str,
    professor: Optional[str],
    location: Optional[str],
    start_time: str,
    end_time: str,
) -> tuple[str, str, str, str, str]:
    return (
        name.strip().lower(),
        _normalize_group_text(professor),
        _normalize_group_text(location),
        start_time.strip(),
        end_time.strip(),
    )


def _find_existing_group_id(
    db: Session,
    timetable_id: int,
    class_data: TimetableClassBase,
) -> Optional[str]:
    """
    수동 입력 시 기존 같은 수업 시그니처가 있으면 같은 그룹으로 묶는다.
    """
    new_signature = _class_signature(
        name=class_data.name,
        professor=class_data.professor,
        location=class_data.location,
        start_time=class_data.start_time,
        end_time=class_data.end_time,
    )

    candidates = db.query(TimetableClass).filter(
        TimetableClass.timetable_id == timetable_id,
        TimetableClass.name == class_data.name,
        TimetableClass.course_group_id.isnot(None),
    ).all()

    for candidate in candidates:
        candidate_signature = _class_signature(
            name=candidate.name,
            professor=candidate.professor,
            location=candidate.location,
            start_time=candidate.start_time,
            end_time=candidate.end_time,
        )
        if candidate_signature == new_signature:
            return candidate.course_group_id
    return None


@router.get("/catalog", response_model=List[CourseCatalogItem])
def get_course_catalog(
    semester: Optional[str] = Query(default=None, description="비우면 현재 학기"),
    q: Optional[str] = Query(default=None, description="과목명 검색어"),
    day: Optional[int] = Query(default=None, ge=0, le=6, description="요일 필터 (0=월~6=일)"),
    limit: int = Query(default=50, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """저장된 수강편람 조회 (검색/필터 지원)"""
    query = db.query(CourseCatalog).filter(CourseCatalog.semester == (semester or get_current_semester()))
    if q:
        query = query.filter(CourseCatalog.name.contains(q))
    if day is not None:
        query = query.filter(CourseCatalog.day == day)
    courses = query.order_by(CourseCatalog.name).limit(limit).all()
    return [CourseCatalogItem.model_validate(c) for c in courses]


@router.get("", response_model=Optional[TimetableResponse])
def get_timetable(
    semester: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """현재 유저의 시간표 조회"""
    query = db.query(UserTimetable).filter(UserTimetable.user_id == current_user.id)

    if semester:
        query = query.filter(UserTimetable.semester == semester)
    else:
        query = query.order_by(UserTimetable.created_at.desc())

    timetable = query.first()
    if not timetable:
        return None

    return TimetableResponse.model_validate(timetable)


@router.post("/classes", response_model=TimetableClassResponse)
def add_class(
    class_data: TimetableClassBase,
    semester: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """수업/일정 개별 추가"""
    _require_time_order(class_data.start_time, class_data.end_time)
    semester = semester or get_current_semester()

    # 시간표가 없으면 생성
    timetable = db.query(UserTimetable).filter(
        UserTimetable.user_id == current_user.id,
        UserTimetable.semester == semester,
    ).first()

    if not timetable:
        timetable = UserTimetable(
            user_id=current_user.id,
            semester=semester,
        )
        db.add(timetable)
        db.flush()

    new_class = TimetableClass(
        timetable_id=timetable.id,
        name=class_data.name,
        professor=class_data.professor,
        location=class_data.location,
        day=class_data.day,
        start_time=class_data.start_time,
        end_time=class_data.end_time,
        course_group_id=_find_existing_group_id(db, timetable.id, class_data) or uuid.uuid4().hex[:16],
    )
    db.add(new_class)
    db.commit()
    db.refresh(new_class)

    return TimetableClassResponse.model_validate(new_class)


@router.patch("/classes/{class_id}", response_model=TimetableClassResponse)
def update_class(
    class_id: int,
    class_data: TimetableClassUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """수업/일정 개별 수정"""
    timetable_class = db.query(TimetableClass).join(UserTimetable).filter(
        TimetableClass.id == class_id,
        UserTimetable.user_id == current_user.id,
    ).first()

    if not timetable_class:
        raise HTTPException(status_code=404, detail="수업을 찾을 수 없습니다.")

    update_data = class_data.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="수정할 항목이 없습니다.")

    _require_time_order(
        update_data.get("start_time") or timetable_class.start_time,
        update_data.get("end_time") or timetable_class.end_time,
    )
    for key, value in update_data.items():
        if value is None and key in ("name", "day", "start_time", "end_time"):
            continue  # 필수 컬럼은 null 로 덮어쓰지 않는다
        setattr(timetable_class, key, value)

    db.commit()
    db.refresh(timetable_class)
    return TimetableClassResponse.model_validate(timetable_class)


@router.delete("/classes/{class_id}")
def delete_class(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """수업/일정 삭제 (동일 그룹 + 완전 동일 시그니처 함께 삭제)"""
    timetable_class = db.query(TimetableClass).join(UserTimetable).filter(
        TimetableClass.id == class_id,
        UserTimetable.user_id == current_user.id,
    ).first()

    if not timetable_class:
        raise HTTPException(status_code=404, detail="수업을 찾을 수 없습니다.")

    deleted_classes: list[TimetableClass]
    if timetable_class.course_group_id:
        deleted_classes = db.query(TimetableClass).filter(
            TimetableClass.timetable_id == timetable_class.timetable_id,
            TimetableClass.course_group_id == timetable_class.course_group_id,
        ).all()
    else:
        deleted_classes = [timetable_class]

    # 인식률/저장 편차로 group_id가 달라도 정보가 완전히 같은 수업은 함께 삭제
    same_signature_classes = db.query(TimetableClass).filter(
        TimetableClass.timetable_id == timetable_class.timetable_id,
        TimetableClass.name == timetable_class.name,
        TimetableClass.professor == timetable_class.professor,
        TimetableClass.location == timetable_class.location,
        TimetableClass.start_time == timetable_class.start_time,
        TimetableClass.end_time == timetable_class.end_time,
    ).all()

    merged_classes = {cls.id: cls for cls in deleted_classes}
    for cls in same_signature_classes:
        merged_classes[cls.id] = cls

    deleted_ids = sorted(merged_classes.keys())
    for cls in merged_classes.values():
        db.delete(cls)
    db.commit()
    return {
        "message": "수업이 삭제되었습니다.",
        "class_id": class_id,
        "deleted_class_ids": deleted_ids,
    }


@router.get("/classes/{class_id}/detail", response_model=ClassDetailResponse)
def get_class_detail(
    class_id: int,
    semester: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """수업 상세 정보 조회 (수강편람 연동)"""
    timetable_class = db.query(TimetableClass).join(UserTimetable).filter(
        TimetableClass.id == class_id,
        UserTimetable.user_id == current_user.id,
    ).first()

    if not timetable_class:
        raise HTTPException(status_code=404, detail="수업을 찾을 수 없습니다.")

    semester = semester or timetable_class.timetable.semester

    # 수강편람에서 일치하는 과목 찾기 (이름 + 요일 + 시작시간)
    catalog = db.query(CourseCatalog).filter(
        CourseCatalog.semester == semester,
        CourseCatalog.name == timetable_class.name,
        CourseCatalog.day == timetable_class.day,
        CourseCatalog.start_time == timetable_class.start_time,
    ).first()

    # 정확한 매칭 실패 시 이름+요일로만 검색
    if not catalog:
        catalog = db.query(CourseCatalog).filter(
            CourseCatalog.semester == semester,
            CourseCatalog.name == timetable_class.name,
            CourseCatalog.day == timetable_class.day,
        ).first()

    return ClassDetailResponse(
        class_id=timetable_class.id,
        name=timetable_class.name,
        professor=timetable_class.professor or (catalog.professor if catalog else None),
        location=timetable_class.location or (catalog.location if catalog else None),
        day=timetable_class.day,
        start_time=timetable_class.start_time,
        end_time=timetable_class.end_time,
        credits=catalog.credits if catalog else None,
        course_type=catalog.course_type if catalog else None,
        class_div=catalog.class_div if catalog else None,
        grade_type=catalog.grade_type if catalog else None,
        dept_name=catalog.dept_name if catalog else None,
        subject_code=catalog.subject_code if catalog else None,
        lecture_type=catalog.lecture_type if catalog else None,
        language=catalog.language if catalog else None,
        capacity=catalog.capacity if catalog else None,
        enrolled=catalog.enrolled if catalog else None,
        hours=catalog.hours if catalog else None,
        target=catalog.target if catalog else None,
        field_area=catalog.field_area if catalog else None,
        field_detail=catalog.field_detail if catalog else None,
    )


@router.delete("")
def delete_timetable(
    semester: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """시간표 전체 삭제"""
    query = db.query(UserTimetable).filter(UserTimetable.user_id == current_user.id)

    if semester:
        query = query.filter(UserTimetable.semester == semester)

    timetable = query.first()
    if not timetable:
        raise HTTPException(status_code=404, detail="시간표가 없습니다.")

    db.delete(timetable)
    db.commit()
    return {"message": "시간표가 삭제되었습니다."}


# ---------------------------------------------------------------------------
# 수강편람에서 과목을 찾아 시간표에 추가 (신규)
# ---------------------------------------------------------------------------

def _catalog_group_id(subject_code: str, class_div: str) -> str:
    """수강편람에서 추가한 수업의 묶음 id. 같은 강좌를 두 번 추가하지 못하게 하는 기준이 된다."""
    return f"catalog:{subject_code}:{class_div}"


@router.get("/catalog/courses", response_model=List[CatalogCourse])
def search_catalog_courses(
    q: str = Query(..., min_length=2, max_length=50, description="과목명 또는 교수명 (2자 이상)"),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """현재 학기 수강편람 검색. 요일별로 나뉜 행을 강좌(과목코드+분반) 단위로 묶어 돌려준다."""
    rows = (
        db.query(CourseCatalog)
        .filter(
            CourseCatalog.semester == get_current_semester(),
            CourseCatalog.subject_code.isnot(None),
            CourseCatalog.name.contains(q) | CourseCatalog.professor.contains(q),
        )
        .order_by(CourseCatalog.name, CourseCatalog.class_div, CourseCatalog.day, CourseCatalog.start_time)
        .limit(limit * 6)  # 강좌 하나가 여러 행이므로 넉넉히 읽고 강좌 수로 자른다
        .all()
    )

    courses: dict[tuple[str, str], CatalogCourse] = {}
    for row in rows:
        key = (row.subject_code, row.class_div or "")
        if key not in courses:
            if len(courses) >= limit:
                break
            courses[key] = CatalogCourse(
                subject_code=row.subject_code, class_div=row.class_div or "", name=row.name,
                professor=row.professor, dept_name=row.dept_name, credits=row.credits,
                course_type=row.course_type, blocks=[],
            )
        courses[key].blocks.append(
            CatalogBlock(day=row.day, start_time=row.start_time, end_time=row.end_time, location=row.location)
        )
    return list(courses.values())


@router.post("/classes/from-catalog", response_model=List[TimetableClassResponse], status_code=201)
def add_class_from_catalog(
    body: CatalogAddRequest,
    semester: Optional[str] = Query(default=None, max_length=20, description="수업을 넣을 내 시간표의 학기. 비우면 현재 학기"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    수강편람 강좌 하나를 내 시간표에 추가한다.
    화·목 수업이면 수업 행이 두 개 생기는데, 한 트랜잭션으로 저장해 일부만 들어가는 일이 없게 한다.
    같은 강좌를 이미 추가했다면 409 로 거절한다(버튼을 두 번 눌러도 중복되지 않는다).
    """
    # 수강편람은 서버의 현재 학기 것을 쓰고, 수업은 화면에서 고른 학기의 시간표에 넣는다
    catalog_semester = get_current_semester()
    semester = semester or catalog_semester
    blocks = (
        db.query(CourseCatalog)
        .filter(
            CourseCatalog.semester == catalog_semester,
            CourseCatalog.subject_code == body.subject_code,
            CourseCatalog.class_div == body.class_div,
        )
        .order_by(CourseCatalog.day, CourseCatalog.start_time)
        .all()
    )
    if not blocks:
        raise HTTPException(status_code=404, detail="수강편람에서 해당 강좌를 찾을 수 없습니다")

    timetable = (
        db.query(UserTimetable)
        .filter(UserTimetable.user_id == current_user.id, UserTimetable.semester == semester)
        .first()
    )
    if not timetable:
        timetable = UserTimetable(user_id=current_user.id, semester=semester)
        db.add(timetable)
        db.flush()

    group_id = _catalog_group_id(body.subject_code, body.class_div)
    already = (
        db.query(TimetableClass)
        .filter(TimetableClass.timetable_id == timetable.id, TimetableClass.course_group_id == group_id)
        .first()
    )
    if already:
        db.rollback()
        raise HTTPException(status_code=409, detail="이미 시간표에 추가한 강좌입니다")

    new_classes = [
        TimetableClass(
            timetable_id=timetable.id, name=b.name, professor=b.professor, location=b.location,
            day=b.day, start_time=b.start_time, end_time=b.end_time, course_group_id=group_id,
        )
        for b in blocks
    ]
    db.add_all(new_classes)
    db.commit()
    for c in new_classes:
        db.refresh(c)
    return [TimetableClassResponse.model_validate(c) for c in new_classes]
