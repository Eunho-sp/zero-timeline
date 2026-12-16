"""
히트맵·추천 시간 계산.

알리미 app/routers/chinba.py 의 _build_heatmap / _build_recommendations 를 그대로 옮겼다(함수 이름만 공개용으로 변경).
"""
import json

from sqlalchemy.orm import Session

from ..databases.models import ChinbaEvent, ChinbaParticipant, ChinbaUnavailability
from ..databases.schemas import ChinbaHeatmapSlot, ChinbaRecommendedTime


def build_heatmap(
    db: Session, event: ChinbaEvent, participants: list[ChinbaParticipant]
) -> list[ChinbaHeatmapSlot]:
    """이벤트의 히트맵 데이터 생성"""
    dates = json.loads(event.dates)
    participant_ids = [p.id for p in participants]

    # 닉네임 맵 구축
    nickname_map = {}
    for p in participants:
        nickname_map[p.id] = p.user.nickname if p.user and p.user.nickname else f"유저{p.user_id}"

    # 불가능 시간 조회
    unavail_map: dict[str, list[str]] = {}
    if participant_ids:
        unavails = (
            db.query(ChinbaUnavailability)
            .filter(ChinbaUnavailability.participant_id.in_(participant_ids))
            .all()
        )
        for u in unavails:
            dt_key = u.unavailable_dt.strftime("%Y-%m-%dT%H:%M:%S")
            if dt_key not in unavail_map:
                unavail_map[dt_key] = []
            unavail_map[dt_key].append(nickname_map.get(u.participant_id, ""))

    # 모든 슬롯 생성
    heatmap = []
    for date_str in dates:
        for hour in range(event.start_hour, event.end_hour):
            for minute in [0, 30]:
                dt_str = f"{date_str}T{hour:02d}:{minute:02d}:00"
                members = unavail_map.get(dt_str, [])
                heatmap.append(ChinbaHeatmapSlot(
                    dt=dt_str,
                    unavailable_count=len(members),
                    unavailable_members=members,
                ))

    return heatmap


def build_recommendations(
    heatmap: list[ChinbaHeatmapSlot], total_participants: int
) -> list[ChinbaRecommendedTime]:
    """추천 시간 계산"""
    if total_participants == 0:
        return []

    # 슬롯을 날짜별로 그룹화
    date_slots: dict[str, list[ChinbaHeatmapSlot]] = {}
    for slot in heatmap:
        date = slot.dt[:10]
        if date not in date_slots:
            date_slots[date] = []
        date_slots[date].append(slot)

    # max_unavailable 0부터 시작하여 연속 슬롯 찾기
    for max_unavail in range(0, total_participants):
        ranges = []
        for date, slots in date_slots.items():
            # 시간순 정렬
            sorted_slots = sorted(slots, key=lambda s: s.dt)
            # 연속 슬롯 그룹핑
            current_start = None
            current_end = None
            current_count = 0

            for slot in sorted_slots:
                if slot.unavailable_count <= max_unavail:
                    slot_time = slot.dt[11:16]
                    # 30분 후 계산
                    h, m = int(slot_time[:2]), int(slot_time[3:5])
                    end_m = m + 30
                    end_h = h
                    if end_m >= 60:
                        end_m -= 60
                        end_h += 1
                    slot_end = f"{end_h:02d}:{end_m:02d}"

                    if current_start is None:
                        current_start = slot_time
                        current_end = slot_end
                        current_count = 1
                    elif slot_time == current_end:
                        current_end = slot_end
                        current_count += 1
                    else:
                        if current_count >= 1:
                            ranges.append((date, current_start, current_end, current_count, max_unavail == 0))
                        current_start = slot_time
                        current_end = slot_end
                        current_count = 1
                else:
                    if current_start is not None and current_count >= 1:
                        ranges.append((date, current_start, current_end, current_count, max_unavail == 0))
                    current_start = None
                    current_end = None
                    current_count = 0

            if current_start is not None and current_count >= 1:
                ranges.append((date, current_start, current_end, current_count, max_unavail == 0))

        # 길이순 정렬 (긴 것 우선)
        ranges.sort(key=lambda r: r[3], reverse=True)

        if ranges:
            return [
                ChinbaRecommendedTime(
                    date=r[0],
                    start_time=r[1],
                    end_time=r[2],
                    available_count=total_participants - max_unavail,
                    all_available=r[4],
                )
                for r in ranges[:5]
            ]

    return []

