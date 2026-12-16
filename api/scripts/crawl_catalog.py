"""
전북대 수강편람(학부·대학원 개설강좌 전체)을 받아 course_catalog 테이블에 넣는다. 학기마다 한 번 실행한다.

    python -m scripts.crawl_catalog            # 현재 학기
    python -m scripts.crawl_catalog 2026-2     # 학기 지정

해당 학기의 기존 데이터 삭제와 새 데이터 저장을 한 트랜잭션으로 처리한다.
받은 데이터가 없으면 기존 데이터를 지우지 않는다.
"""
import logging
import sys

from app.databases import Base, CourseCatalog, SessionLocal, engine
from app.services.course_catalog import fetch_course_catalog
from app.services.semester import get_current_semester


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    semester = sys.argv[1] if len(sys.argv) > 1 else get_current_semester()

    rows = fetch_course_catalog(semester)
    if not rows:
        sys.exit(f"{semester}: 받은 데이터가 없습니다. 기존 데이터는 그대로 둡니다.")

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        deleted = db.query(CourseCatalog).filter(CourseCatalog.semester == semester).delete()
        db.add_all(CourseCatalog(semester=semester, **row) for row in rows)
        db.commit()
        print(f"{semester}: 기존 {deleted}행 삭제, {len(rows)}행 저장")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
