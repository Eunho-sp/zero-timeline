"""
테스트 공통 준비.

- DB: 테스트마다 새로 만드는 SQLite 인메모리 (외래키 검사 켬)
      TEST_DATABASE_URL 을 주면 그 DB(PostgreSQL 등)에서 돈다. 테스트마다 테이블을 전부 지우므로
      실수로 실제 DB 를 가리키지 않도록 이름이 _test 로 끝나는 DB 만 받는다.
- 인증: 실제 JWT 를 발급해 Authorization 헤더로 보낸다. 의존성을 바꿔치기하지 않으므로
  서버의 인증 코드가 그대로 실행되고, 한 테스트에서 여러 사용자를 동시에 쓸 수 있다.

역할별 픽스처 이름(user_captain, team_with_members, captain_client ...)은 알리미 테스트에서 가져왔다.
"""
import os

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("DATABASE_URL", "sqlite://")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.databases.connection import Base, enable_sqlite_foreign_keys, get_db
from app.databases.models import ChinbaTeam, ChinbaTeamInvitation, ChinbaTeamMember, User
from app.main import app
from app.services.auth import create_access_token, hash_password

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if TEST_DATABASE_URL:
    if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL 의 DB 이름은 _test 로 끝나야 합니다 (테스트가 테이블을 지웁니다)")
    engine = create_engine(TEST_DATABASE_URL)
else:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_sqlite_foreign_keys(engine)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

TEST_PASSWORD = "password1234"
_PASSWORD_HASH = hash_password(TEST_PASSWORD)


@pytest.fixture(scope="function")
def db():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield session
    finally:
        app.dependency_overrides.clear()
        session.close()
        Base.metadata.drop_all(bind=engine)


def make_user(db, user_id: int, nickname: str) -> User:
    user = User(id=user_id, email=f"user{user_id}@test.com", nickname=nickname, password_hash=_PASSWORD_HASH)
    db.add(user)
    db.commit()
    return user


def client_for(user: User, **kwargs) -> TestClient:
    """해당 사용자의 토큰을 실어 보내는 클라이언트."""
    return TestClient(app, headers={"Authorization": f"Bearer {create_access_token(user.id)}"}, **kwargs)


@pytest.fixture(scope="function")
def anon_client(db):
    """로그인하지 않은 클라이언트."""
    return TestClient(app)


# ---------- 사용자 ----------

@pytest.fixture(scope="function")
def user_captain(db):
    return make_user(db, 10, "팀장")


@pytest.fixture(scope="function")
def user_vice_captain(db):
    return make_user(db, 15, "부회장")


@pytest.fixture(scope="function")
def user_executive(db):
    return make_user(db, 20, "임원")


@pytest.fixture(scope="function")
def user_member(db):
    return make_user(db, 30, "팀원")


@pytest.fixture(scope="function")
def user_outsider(db):
    """어느 동아리에도 속하지 않은 사용자."""
    return make_user(db, 40, "외부인")


# ---------- 동아리 ----------

@pytest.fixture(scope="function")
def team(db, user_captain):
    """팀장만 있는 동아리."""
    t = ChinbaTeam(name="테스트팀", creator_id=user_captain.id, invite_code="test1234", member_count=1, status="active")
    db.add(t)
    db.flush()
    db.add(ChinbaTeamMember(team_id=t.id, user_id=user_captain.id, role="captain"))
    db.add(ChinbaTeamInvitation(team_id=t.id, invite_code="test1234", created_by=user_captain.id))
    db.commit()
    return t


@pytest.fixture(scope="function")
def team_with_members(db, team, user_executive, user_member):
    """팀장 + 임원 + 팀원."""
    db.add_all([
        ChinbaTeamMember(team_id=team.id, user_id=user_executive.id, role="executive"),
        ChinbaTeamMember(team_id=team.id, user_id=user_member.id, role="member"),
    ])
    team.member_count = 3
    db.commit()
    return team


@pytest.fixture(scope="function")
def team_with_vice_captain(db, team_with_members, user_vice_captain):
    """팀장 + 부회장 + 임원 + 팀원."""
    db.add(ChinbaTeamMember(team_id=team_with_members.id, user_id=user_vice_captain.id, role="vice_captain"))
    team_with_members.member_count = 4
    db.commit()
    return team_with_members


# ---------- 역할별 클라이언트 ----------

@pytest.fixture(scope="function")
def captain_client(db, user_captain):
    return client_for(user_captain)


@pytest.fixture(scope="function")
def vice_captain_client(db, user_vice_captain):
    return client_for(user_vice_captain)


@pytest.fixture(scope="function")
def executive_client(db, user_executive):
    return client_for(user_executive)


@pytest.fixture(scope="function")
def member_client(db, user_member):
    return client_for(user_member)


@pytest.fixture(scope="function")
def outsider_client(db, user_outsider):
    return client_for(user_outsider)


def _make_team_client(db, user, monkeypatch=None):
    """알리미 테스트가 쓰던 헬퍼 이름. 가져온 test_api_teams.py 가 그대로 돌도록 남겼다."""
    return client_for(user)
