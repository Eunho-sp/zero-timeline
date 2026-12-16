"""zero-timeline API 진입점."""
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import settings
from .databases import Base, engine
from .routers import auth, chinba, stats, team_events, teams, timetable

logger = logging.getLogger("zero-timeline")

app = FastAPI(title="zero-timeline API", version="1.0.0", root_path="")

if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,  # 쿠키가 아니라 Authorization 헤더로 인증한다
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.on_event("startup")
def create_tables() -> None:
    # 스키마 이력 관리 없이 모델 기준으로 테이블을 만든다 (이미 있으면 건드리지 않는다)
    Base.metadata.create_all(bind=engine)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """예상하지 못한 오류. 세션은 커밋 없이 닫히므로 진행 중이던 변경은 저장되지 않는다."""
    logger.exception("unhandled error: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "처리 중 오류가 발생했습니다. 변경 사항은 저장되지 않았습니다."},
    )


app.include_router(auth.router)
app.include_router(chinba.router)
app.include_router(teams.router)
app.include_router(team_events.router)
app.include_router(team_events.timetable_router)
app.include_router(timetable.router)
app.include_router(stats.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}
