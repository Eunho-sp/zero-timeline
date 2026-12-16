"""
인증 (신규 작성).

알리미의 OAuth·Redis 기반 인증은 가져오지 않았다. 라우터가 쓰던 의존성 이름
(get_current_user, get_current_user_optional)만 같게 맞춰 라우터 수정을 줄였다.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from ..core.config import settings
from ..databases import User, get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)

# bcrypt 는 72바이트까지만 쓴다. 그보다 긴 비밀번호는 가입 단계에서 거절한다.
MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="로그인이 필요합니다",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _resolve_user(token: Optional[str], db: Session) -> Optional[User]:
    """토큰이 유효하고 활성 사용자를 가리키면 그 사용자, 아니면 None."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        return None
    return user


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """인증이 필요한 API 용. 실패하면 401."""
    user = _resolve_user(token, db)
    if user is None:
        raise _credentials_exception()
    return user


def get_current_user_optional(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> Optional[User]:
    """로그인 여부만 알고 싶은 API 용. 실패해도 None."""
    return _resolve_user(token, db)
