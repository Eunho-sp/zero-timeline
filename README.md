# 제로타임라인 (zero-timeline)

모임 시간을 정하는 일정 조율 웹서비스. 2026-2 웹서비스설계 Term Project.

> 주최자가 후보 날짜를 열면 참여자가 **안 되는 시간**을 입력하고,
> 주최자(또는 동아리 운영진)가 겹치지 않는 시간으로 **확정**한다.

알리미(제로타임)에서 개발하던 타임라인 기능의 코드를 가져와 별개의 서비스로 새로 구성했다.
가져온 부분, 새로 만든 부분, 바꾼 이유는 보고서(`docs/report.pdf`)에 정리한다.

## 핵심 흐름

```
모집중(active) ──확정──▶ 확정(confirmed) ──완료──▶ 완료(completed)
   │   │                      │
   │   └─ 날짜 경과(자동) ─▶ 만료(expired)
   └────────취소──────────────┴──취소──▶ 취소(cancelled)
```

완료·취소·만료는 종료 상태라 이후 어떤 변경도 거절한다.

| 행동           | 실행 주체                                 | 허용 조건                                                                        |
| -------------- | ----------------------------------------- | -------------------------------------------------------------------------------- |
| 일정 생성      | 로그인 사용자 (동아리 일정은 운영진 이상) | 제목, 오늘 이후의 중복 없는 날짜                                                 |
| 참여           | 로그인 사용자 (동아리 일정은 멤버)        | 모집중                                                                           |
| 불가 시간 입력 | 참여자 본인                               | 모집중, 후보 날짜·시간 범위 안의 30분 단위                                       |
| 확정           | 만든 사람 또는 동아리 운영진 이상         | 모집중, 제출자 1명 이상, 구간이 후보 범위 안                                     |
| 제목 수정      | 만든 사람                                 | 모집중 (후보 날짜는 바꿀 수 없다 — 제출된 불가 시간이 날짜 기준으로 저장돼 있다) |
| 완료           | 확정 권한과 동일                          | 확정 상태                                                                        |
| 취소           | 확정 권한과 동일                          | 모집중 또는 확정                                                                 |
| 삭제           | 만든 사람                                 | 다른 참여자의 제출이 없을 때만 (있으면 취소로 처리)                              |

확정은 일정 상태·확정 시간과 참여자별 참석 가능 여부 기록을 **한 트랜잭션**으로 저장한다.
규칙은 `api/app/services/event_rules.py` 한 곳에 있고, 확정 처리는 `api/app/routers/chinba.py`의 `confirm_event`에 있다.

동아리 역할: 회장 > 부회장 > 운영진 > 멤버. 역할별 권한은 `api/app/routers/teams.py`와 `api/app/constants/team_roles.py` 참고.

## 사용 기술

| 영역   | 기술                                                               |
| ------ | ------------------------------------------------------------------ |
| 서버   | Python 3.12, FastAPI, SQLAlchemy 2, PyJWT, bcrypt                  |
| DB     | PostgreSQL 16 (로컬·테스트는 SQLite도 가능)                        |
| 화면   | Next.js 16 (정적 export), React 19, TanStack Query, Tailwind CSS 4 |
| 배포   | Docker Compose — nginx(화면 + `/api` 프록시), api, db              |
| 테스트 | pytest (서버), vitest (화면의 순수 함수)                           |

## 구조

```
api/        FastAPI 서버
  app/routers/      auth, chinba(일정), teams, team_events, timetable
  app/services/     event_rules(상태·권한 규칙), auth, heatmap, semester
  app/databases/    models, schemas, connection
  app/tests/        자동화 테스트
  scripts/init_db.py        테이블 생성 + 예시 데이터
  scripts/crawl_catalog.py  전북대 수강편람 수집 (학기당 한 번)
web/        Next.js 화면 (홈·동아리·MY 탭)
  app/(main)/chinba/   홈, 일정 생성·상세, 동아리, MY
docs/       report.pdf
docker-compose.yml
```

## 실행 (Docker — 로컬과 JCloud 공통)

Docker와 Docker Compose가 필요하다.

```bash
# 1. 환경변수 파일 만들기
cp .env.example .env
#    .env 를 열어 POSTGRES_PASSWORD, SECRET_KEY, SEED_PASSWORD, WEB_PORT 를 채운다

# 2. 빌드 후 실행
docker compose up -d --build

# 3. DB 초기화 + 예시 데이터 (테스트 계정 비밀번호 = .env 의 SEED_PASSWORD)
docker compose exec api python -m scripts.init_db

# 4. (선택) 전북대 이번 학기 수강편람 받기 — MY 화면의 "수강편람에서 찾기"에 쓰인다. 요청 6회, 약 20초
docker compose exec api python -m scripts.crawl_catalog
```

브라우저에서 `http://<서버 주소>:<WEB_PORT>` 로 접속한다. 화면은 `/`, API는 같은 주소의 `/api/` 아래에 있다.
API 문서(Swagger)는 `/api/docs`.

예시 데이터를 처음 상태로 되돌리려면:

```bash
docker compose exec api python -m scripts.init_db --reset
```

### 환경변수

| 이름                          | 설명                                                          |
| ----------------------------- | ------------------------------------------------------------- |
| `POSTGRES_PASSWORD`           | PostgreSQL 비밀번호                                           |
| `SECRET_KEY`                  | JWT 서명 키. 길고 무작위인 값 (없으면 서버가 시작을 거부한다) |
| `SEED_PASSWORD`               | 예시 데이터 테스트 계정의 비밀번호 (8자 이상)                 |
| `WEB_PORT`                    | 외부에 여는 포트 (기본 80)                                    |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 로그인 유지 시간(분, 기본 720)                                |

비밀번호·키는 저장소에 넣지 않는다. `.env`는 `.gitignore`에 들어 있다.

### 예시 데이터

`scripts/init_db.py`가 만드는 계정 (비밀번호는 모두 `SEED_PASSWORD`):

| 이메일                    | 역할                        |
| ------------------------- | --------------------------- |
| `captain@zerotimeline.kr` | 동아리 회장                 |
| `vice@zerotimeline.kr`    | 부회장                      |
| `staff@zerotimeline.kr`   | 운영진                      |
| `member@zerotimeline.kr`  | 일반 멤버 (시간표 등록됨)   |
| `guest@zerotimeline.kr`   | 동아리에 속하지 않은 사용자 |

일정 4개: 모집중인 동아리 일정, 모집중인 개인 일정, 확정된 일정, 취소된 일정.

## 실행 (Docker 없이 개발용)

```bash
# 서버 (SQLite 파일 사용)
cd api
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
export SECRET_KEY=dev-only-key SEED_PASSWORD=devpassword   # PowerShell: $env:SECRET_KEY="..."
python -m scripts.init_db
uvicorn app.main:app --reload --port 8000

# 화면 (다른 터미널) — /api 요청을 127.0.0.1:8000 으로 넘긴다
cd web
npm install
npm run dev        # http://localhost:3000
```

## 테스트

```bash
cd api && python -m pytest          # 서버: 업무 규칙·권한·중복 요청·트랜잭션
cd web && npm test                  # 화면: 시간 슬롯 계산 등 순수 함수
cd web && npm run lint && npm run typecheck && npm run build
```

서버 테스트는 기본으로 메모리 SQLite를 쓰므로 DB를 띄울 필요가 없다.
실제 배포와 같은 PostgreSQL에서 돌리려면 `TEST_DATABASE_URL`에 **테스트 전용 DB**를 준다.
테스트가 테이블을 지우므로 이름이 `_test`로 끝나는 DB만 받는다.

| 파일                          | 검증 내용                                                                                |
| ----------------------------- | ---------------------------------------------------------------------------------------- |
| `test_event_flow.py`          | 확정·완료·취소·만료 상태 전이, 권한 위반, 잘못된 시간, 중복 확정, 확정 도중 오류 시 롤백 |
| `test_event_update.py`        | 제목 수정: 만든 사람만, 모집중일 때만, 잘못된 제목 거절, 입력된 시간 유지                |
| `test_event_participation.py` | 생성·참여·불가 시간 검증, 삭제 규칙, 동아리 일정 접근, 시간표 연동                       |
| `test_api_teams.py`           | 동아리 역할별 권한 (회장·부회장·운영진·멤버)                                             |
| `test_auth.py`                | 가입·로그인, 비밀번호 해시 저장, 인증 필요한 API 차단                                    |
| `test_course_catalog.py`      | 수업시간 표기 변환, 수강편람 검색, 시간표에 추가(중복 거절)                              |

## 주요 API

| 메서드 · 경로                                           | 역할                                                     |
| ------------------------------------------------------- | -------------------------------------------------------- |
| `POST /auth/signup`, `POST /auth/login`, `GET /auth/me` | 가입, 로그인, 내 정보                                    |
| `POST /chinba/events`                                   | 개인 일정 생성                                           |
| `GET /chinba/events/{id}`                               | 상세 (히트맵·추천 시간·확정 정보)                        |
| `POST /chinba/events/{id}/join`                         | 참여                                                     |
| `PATCH /chinba/events/{id}`                             | 제목 수정                                                |
| `PUT /chinba/events/{id}/my-unavailability`             | 불가 시간 저장 (전체 교체)                               |
| `POST /chinba/events/{id}/import-timetable`             | 내 시간표를 불가 시간으로 불러오기                       |
| `POST /chinba/events/{id}/confirm`                      | **확정**                                                 |
| `PATCH /chinba/events/{id}/complete`                    | 완료                                                     |
| `POST /chinba/events/{id}/cancel`                       | 취소                                                     |
| `DELETE /chinba/events/{id}`                            | 삭제                                                     |
| `GET /chinba/my-events`                                 | 내가 참여한 일정                                         |
| `/chinba/teams/...`                                     | 동아리 생성·가입·멤버·역할·위임·탈퇴·초대코드            |
| `POST·GET /chinba/teams/{id}/events`                    | 동아리 일정 생성(운영진)·목록                            |
| `/timetable`, `/timetable/classes`                      | 시간표 수업 등록·수정·삭제                               |
| `GET /timetable/catalog/courses?q=`                     | 수강편람 검색 (과목명·교수명)                            |
| `POST /timetable/classes/from-catalog`                  | 수강편람 강좌를 내 시간표에 추가 (요일별 수업을 한 번에) |

## 알려진 제한

- 수강편람은 `scripts/crawl_catalog.py`를 실행한 시점의 데이터다. 자동 갱신은 없다. 정규 학기(1·2학기)의 학부·대학원 강좌를 받고, 수업시간이 없는 강좌는 빠진다(2026-2학기 5,020개 중 2개). 수강편람에 없는 일정은 직접 등록한다.
- "현재 학기"는 3~8월이 1학기, 9~12월이 2학기이고, 1~2월에는 전년도 2학기를 그대로 쓴다. 계절학기 시간표는 따로 다루지 않는다.
- 로그인 토큰은 브라우저 저장소에 두고 만료 시 다시 로그인한다(리프레시 토큰 없음).
- 구독은 안내 버튼만 있고 결제·유료 기능은 없다.
- 알림(확정 통지)은 없다. 참여자는 일정 화면에서 상태를 확인한다.
