"""회원가입·로그인·인증 검사."""
from fastapi.testclient import TestClient

from app.databases.models import User
from app.main import app

SIGNUP = {"email": "new@test.com", "password": "password1234", "nickname": "새회원"}


def test_signup_stores_hash_not_password(db, anon_client):
    res = anon_client.post("/auth/signup", json=SIGNUP)
    assert res.status_code == 201
    assert res.json()["user"]["email"] == "new@test.com"

    user = db.query(User).filter(User.email == "new@test.com").one()
    assert user.password_hash != SIGNUP["password"]
    assert user.password_hash.startswith("$2")  # bcrypt 해시
    assert "password" not in res.json()["user"]


def test_signup_duplicate_email_rejected(db, anon_client):
    assert anon_client.post("/auth/signup", json=SIGNUP).status_code == 201
    # 대소문자·공백만 다른 같은 이메일도 중복으로 본다
    res = anon_client.post("/auth/signup", json={**SIGNUP, "email": "NEW@test.com"})
    assert res.status_code == 409
    assert db.query(User).count() == 1


def test_signup_validation(db, anon_client):
    assert anon_client.post("/auth/signup", json={**SIGNUP, "password": "short"}).status_code == 422
    assert anon_client.post("/auth/signup", json={**SIGNUP, "email": "not-an-email"}).status_code == 422
    assert anon_client.post("/auth/signup", json={**SIGNUP, "nickname": "   "}).status_code == 400
    assert db.query(User).count() == 0


def test_login_and_me(db, anon_client):
    anon_client.post("/auth/signup", json=SIGNUP)
    res = anon_client.post("/auth/login", json={"email": SIGNUP["email"], "password": SIGNUP["password"]})
    assert res.status_code == 200
    token = res.json()["access_token"]

    me = TestClient(app, headers={"Authorization": f"Bearer {token}"}).get("/auth/me")
    assert me.status_code == 200
    assert me.json()["nickname"] == "새회원"


def test_login_wrong_password_and_unknown_email_same_response(db, anon_client):
    anon_client.post("/auth/signup", json=SIGNUP)
    wrong = anon_client.post("/auth/login", json={"email": SIGNUP["email"], "password": "wrong-password"})
    unknown = anon_client.post("/auth/login", json={"email": "nobody@test.com", "password": "password1234"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_protected_api_requires_valid_token(db, anon_client):
    assert anon_client.get("/auth/me").status_code == 401
    assert anon_client.get("/chinba/my-events").status_code == 401
    assert anon_client.post("/chinba/events", json={"title": "x", "dates": ["2099-01-01"]}).status_code == 401

    forged = TestClient(app, headers={"Authorization": "Bearer not.a.token"})
    assert forged.get("/auth/me").status_code == 401


def test_inactive_user_token_rejected(db, user_member, member_client):
    assert member_client.get("/auth/me").status_code == 200
    user_member.is_active = False
    db.commit()
    assert member_client.get("/auth/me").status_code == 401
