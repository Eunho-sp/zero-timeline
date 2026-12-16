"""
전북대 수강편람(개설강좌) 수집.

- parse_schedule 과 교시 표: 알리미 app/services/crawler/parsers/course_catalog.py 에서 가져왔다(14·15교시만 추가).
- fetch_course_catalog: 새로 작성. 알리미가 쓰던 OASIS 서버는 폐쇄되어, 학교 통합정보시스템의
  공개 개설강좌 조회 화면(https://jump.jbnu.ac.kr/link?div=sucrPlan)이 쓰는 조회 주소로 바꿨다.
  로그인이 필요 없는 공개 화면이며, 배포할 때 한 번만 실행한다(scripts/crawl_catalog.py).
"""
import json
import logging
import re
import time
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar
from typing import Optional

logger = logging.getLogger(__name__)

# ==================== 수업시간 표기 → 시각 (원본 그대로) ====================
# 교시-A = 해당 교시 시작(:00), 교시-B = 해당 교시 30분(:30). 예) "6-A" → 14:00, "6-B" → 14:30
_PERIOD_BASE_HOUR: dict[int, int] = {
    0: 8, 1: 9, 2: 10, 3: 11, 4: 12, 5: 13, 6: 14, 7: 15, 8: 16, 9: 17, 10: 18, 11: 19, 12: 20, 13: 21,
    14: 22, 15: 23,  # 원본 표에는 없던 야간 교시. 실제 수강편람에 '월 14-A' 같은 표기가 있어 추가했다
}

_DAY_MAP: dict[str, int] = {"월": 0, "화": 1, "수": 2, "목": 3, "금": 4, "토": 5, "일": 6}


def _slot_to_minutes(period: int, half: str) -> int:
    """교시와 A/B를 분(0=00:00 기준) 단위로 변환"""
    base_hour = _PERIOD_BASE_HOUR.get(period)
    if base_hour is None:
        raise ValueError(f"알 수 없는 교시: {period}")
    return base_hour * 60 + (0 if half.upper() == "A" else 30)


def _minutes_to_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_schedule(daytmctnt: str) -> list[dict]:
    """
    수업시간 문자열 → [{day: int, start_time: str, end_time: str}, ...]

    입력 예) "화 1-A,화 1-B,목 1-A,목 1-B"
    출력 예) [{"day": 1, "start_time": "09:00", "end_time": "10:00"},
              {"day": 3, "start_time": "09:00", "end_time": "10:00"}]

    같은 요일에 떨어져 있는 시간대는 블록을 나눠서 돌려준다.
    """
    if not daytmctnt or not daytmctnt.strip():
        return []

    day_slots: dict[int, list[tuple[int, str, int]]] = {}
    for token in daytmctnt.split(","):
        token = token.strip()
        m = re.match(r"([월화수목금토일])\s*(\d{1,2})-([AB])", token)
        if not m:
            continue
        day_int = _DAY_MAP.get(m.group(1))
        if day_int is None:
            continue
        period, half = int(m.group(2)), m.group(3)
        try:
            mins = _slot_to_minutes(period, half)
        except ValueError:
            continue
        day_slots.setdefault(day_int, []).append((period, half, mins))

    result = []
    for day_int, slots in sorted(day_slots.items()):
        slots.sort(key=lambda x: x[2])
        blocks: list[list[tuple]] = []
        for slot in slots:
            if not blocks or slot[2] - blocks[-1][-1][2] > 30:
                blocks.append([slot])
            else:
                blocks[-1].append(slot)
        for block in blocks:
            result.append({
                "day": day_int,
                "start_time": _minutes_to_hhmm(block[0][2]),
                "end_time": _minutes_to_hhmm(block[-1][2] + 30),
            })
    return result


# ==================== 수집 (신규) ====================

BASE_URL = "https://jump.jbnu.ac.kr"
ENTRY_URL = f"{BASE_URL}/link?div=sucrPlan"
ONLOAD_URL = f"{BASE_URL}/SCH/SucrLessnSbjctInq/onLoad.do"
LIST_URL = f"{BASE_URL}/SCH/SucrLessnSbjctInq/list.do"

# "2026-2" 의 뒷자리 → 학기 코드 (정규 학기만 다룬다)
SEMESTER_CODES = {"1": "SUSR016.010", "2": "SUSR016.020"}
# 조회 화면의 "구분" 선택지. 구분마다 한 번씩 조회하면 그 학기의 모든 개설강좌가 나온다.
# 화면에는 계절학기(8)·특별학기(9)·영어(10)도 있지만, 8·9는 다른 학기이고 10은 아래 구분들에 이미 들어 있다.
# (2026-2학기에 전 구분을 조회해 대조했다: 학부전공은 단과대학별 합과 같았고, 영어 강좌는 모두 아래에 포함되었다.)
CERT_DIVISIONS = {"1": "학부전공", "2": "교양", "3": "교직", "4": "군사학", "5": "대학원", "7": "일반선택"}

REQUEST_FIELDS = [
    "strYrsa", "strSemstrCd", "strOpnltDivCd", "strEngLctrYn", "strCertDivCd", "strSbjctNm", "strProfNo",
    "strProfNm", "strMngClgCd", "strMngScsbjtCd", "strScyrDivCd", "strRlmDivCd", "strCultDivCd", "strMtcltnYr",
    "strGdMngClgCd", "strGdMngScsbjtCd", "strLanDivcd", "strLang",
]


def _encode_request(values: dict[str, str]) -> bytes:
    """
    조회 화면이 보내는 것과 같은 폼 형식으로 만든다.
    값마다 '@d1#이름' 을 붙이고, 끝에 이 묶음이 dmReqKey 라는 표시를 단다.
    (JSON 으로 보내면 서버가 조건을 읽지 못해 빈 결과를 돌려준다.)
    """
    pairs = [(f"@d1#{name}", values.get(name, "")) for name in REQUEST_FIELDS]
    pairs += [("@d#", "@d1#"), ("@d1#", "dmReqKey"), ("@d1#tp", "dm")]
    return urllib.parse.urlencode(pairs).encode("utf-8")


def _clean(value) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _to_int(value) -> Optional[int]:
    try:
        return int(value) if value is not None and str(value).strip() != "" else None
    except (TypeError, ValueError):
        return None


def rows_to_catalog(rows: list[dict]) -> list[dict]:
    """조회 응답 행 → course_catalog 행. 수업시간이 없는 강좌(원격 등)는 뺀다. 한 강좌가 요일별로 여러 행이 된다."""
    result = []
    seen: set[tuple] = set()
    for row in rows:
        name = _clean(row.get("SBJCT_NM"))
        key = (row.get("SBJCT_CD"), row.get("DVCLS_NO"))
        if not name or key in seen:
            continue
        seen.add(key)
        schedule_raw = _clean(row.get("DOW_HR_CN"))
        for block in parse_schedule(schedule_raw or ""):
            result.append({
                "name": name,
                "credits": _to_int(row.get("ESTBL_PNT")),
                "professor": _clean(row.get("STAFFNM")),
                "location": _clean(row.get("DONG_RMNM_CN")),
                "schedule_raw": schedule_raw,
                "day": block["day"],
                "start_time": block["start_time"],
                "end_time": block["end_time"],
                "subject_code": _clean(row.get("SBJCT_CD")),
                "class_div": _clean(row.get("DVCLS_NO")),
                "course_type": _clean(row.get("CMCRS_DIVCDNM")),
                "grade_type": _clean(row.get("RLT_ABSLT_EVL_DIVCDNM")),
                "dept_name": _clean(row.get("MNG_SCSBJT_CDNM")),
                "lecture_type": _clean(row.get("OPNLT_DIVCDNM")),
                "language": _clean(row.get("LCTR_LANG_DIVCDNM")),
                "capacity": _to_int(row.get("PRM_NMPR_CNT")),
                "enrolled": _to_int(row.get("TLSN_RCNT")),
                "hours": _to_int(row.get("HR_CNT")),
                "target": _clean(row.get("ATNLC_TRGT_DIVCDNM")),
                "field_area": _clean(row.get("RLM_DIVCDNM")),
                "field_detail": _clean(row.get("CULT_RLM_DIVCDNM")),
            })
    return result


def fetch_course_catalog(semester: str, delay_seconds: float = 1.0) -> list[dict]:
    """
    한 학기의 개설강좌 전체(학부·대학원)를 받아 course_catalog 행 목록으로 돌려준다. semester 예: "2026-2".
    학교 서버에 부담을 주지 않도록 요청 사이에 delay_seconds 만큼 쉰다 (구분마다 1회, 모두 6회).
    """
    try:
        year, term = semester.split("-", 1)
        semester_code = SEMESTER_CODES[term]
    except (ValueError, KeyError):
        raise ValueError(f"지원하지 않는 학기: {semester} (예: 2026-1, 2026-2)")

    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    headers = {
        "User-Agent": "Mozilla/5.0 (zero-timeline course catalog importer)",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": ENTRY_URL,
    }

    def post(url: str, values: dict[str, str]) -> dict:
        request = urllib.request.Request(url, data=_encode_request(values), headers=headers, method="POST")
        with opener.open(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if "ERRMSGINFO" in payload:
            raise RuntimeError(f"수강편람 서버 오류: {payload['ERRMSGINFO'].get('ERRMSG')}")
        return payload

    opener.open(urllib.request.Request(ENTRY_URL, headers={"User-Agent": headers["User-Agent"]}), timeout=30).read()
    base = {"strYrsa": year, "strSemstrCd": semester_code, "strLanDivcd": "CCMN101.KOR", "strLang": "ko"}

    rows: list[dict] = []
    for cert, label in CERT_DIVISIONS.items():
        time.sleep(delay_seconds)
        found = post(LIST_URL, {**base, "strCertDivCd": cert}).get("dsEstSbjList") or []
        logger.info("수강편람 %s %s: %d건", semester, label, len(found))
        rows.extend(found)

    return rows_to_catalog(rows)
