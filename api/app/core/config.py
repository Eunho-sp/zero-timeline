"""환경변수 설정. 항목 설명은 저장소 루트의 .env.example 참고."""
import os


class Settings:
    # 로컬에서 Postgres 없이도 바로 실행되도록 기본값은 SQLite 파일
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./dev.db")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
    # 쉼표로 구분한 허용 출처. nginx 로 같은 출처에서 서비스하면 비워 둬도 된다.
    CORS_ORIGINS: list[str] = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]


settings = Settings()

if not settings.SECRET_KEY:
    # 비밀키 없이 뜨면 누구나 토큰을 위조할 수 있으므로 기본값을 두지 않는다
    raise RuntimeError("SECRET_KEY 환경변수가 필요합니다 (.env.example 참고)")
