"""회원가입·로그인 (신규 작성). 비밀번호는 bcrypt 해시로만 저장한다."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..databases import User, get_db
from ..databases.schemas import LoginRequest, NicknameUpdate, SignupRequest, TokenResponse, UserResponse
from ..services.auth import (
    MAX_PASSWORD_BYTES,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _normalize_email(email: str) -> str:
    return email.strip().lower()


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, db: Session = Depends(get_db)):
    email = _normalize_email(body.email)
    nickname = body.nickname.strip()
    if not nickname:
        raise HTTPException(status_code=400, detail="닉네임을 입력해주세요")
    if len(body.password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise HTTPException(status_code=400, detail="비밀번호가 너무 깁니다")

    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="이미 가입된 이메일입니다")

    user = User(email=email, password_hash=hash_password(body.password), nickname=nickname)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # 같은 이메일로 동시에 가입한 경우: 유니크 제약이 두 번째를 막는다
        db.rollback()
        raise HTTPException(status_code=409, detail="이미 가입된 이메일입니다")
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id), user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == _normalize_email(body.email)).first()
    # 이메일이 없는 경우와 비밀번호가 틀린 경우를 같은 메시지로 응답해 가입 여부를 알려주지 않는다
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다")
    return TokenResponse(access_token=create_access_token(user.id), user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
def update_me(
    body: NicknameUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    nickname = body.nickname.strip()
    if not nickname:
        raise HTTPException(status_code=400, detail="닉네임을 입력해주세요")
    current_user.nickname = nickname
    db.commit()
    db.refresh(current_user)
    return current_user
