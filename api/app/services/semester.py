"""
현재 학기 계산.

원본은 chinba.py 와 timetable.py 가 서로 다른 기준을 쓰고, 방학을 별도 학기(summer/winter)로 봤다.
그러면 1월 1일에 학기가 바뀌어 등록해 둔 시간표와 수강편람이 갑자기 "없는 것"이 된다.
여기서는 기준을 하나로 합치고, 방학에는 직전 정규 학기를 그대로 쓴다.
"""
from datetime import datetime
from typing import Optional

from ..databases.models import get_kst_now


def get_current_semester(now: Optional[datetime] = None) -> str:
    """
    3~8월 → 그 해 1학기, 9~12월 → 그 해 2학기, 1~2월 → 전년도 2학기.
    예: 2026-12-15 → '2026-2', 2027-01-10 → '2026-2', 2027-03-02 → '2027-1'
    """
    now = now or get_kst_now()
    if now.month <= 2:
        return f"{now.year - 1}-2"
    if now.month <= 8:
        return f"{now.year}-1"
    return f"{now.year}-2"
