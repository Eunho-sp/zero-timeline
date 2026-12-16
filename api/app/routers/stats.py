"""통계. 알리미 app/routers/stats.py 의 동아리 수 집계만 가져왔다 (홈 화면 배너용, 로그인 없이 조회)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..databases import ChinbaTeam, get_db
from ..databases.models import get_kst_now

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/teams")
def get_team_stats(db: Session = Depends(get_db)):
    total = db.query(ChinbaTeam).filter(ChinbaTeam.status == "active").count()
    return {"total_teams": total, "updated_at": get_kst_now().isoformat()}
