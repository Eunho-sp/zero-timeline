"""
Teams API 계약 테스트 — 역할(회장·부회장·운영진·멤버)별 권한.

알리미 app/tests/test_api_teams.py 에서 가져왔다. 구독 관련 단언·테스트만 제거하고
사용자 생성 코드를 새 User 모델에 맞췄다.
"""
from datetime import timedelta

import pytest

from app.databases.models import (
    User,
    ChinbaTeam,
    ChinbaTeamMember,
    ChinbaTeamInvitation,
    get_kst_now,
)


# ===========================================================================
# 1. POST /chinba/teams — 팀 생성
# ===========================================================================

class TestCreateTeam:
    def test_create_team_success(self, captain_client, db, user_captain):
        """POST /chinba/teams -> 201"""
        response = captain_client.post("/chinba/teams", json={
            "name": "코딩동아리",
            "description": "설명",
            "category": "동아리",
        })
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "코딩동아리"
        assert data["description"] == "설명"
        assert data["category"] == "동아리"
        assert data["member_count"] == 1
        assert data["my_role"] == "captain"
        assert data["status"] == "active"
        assert len(data["invite_code"]) == 8

        # DB: team, member, invitation 생성 확인
        team = db.query(ChinbaTeam).filter(ChinbaTeam.name == "코딩동아리").first()
        assert team is not None
        member = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        assert member is not None
        assert member.role == "captain"
        inv = db.query(ChinbaTeamInvitation).filter(
            ChinbaTeamInvitation.team_id == team.id,
        ).first()
        assert inv is not None
        assert inv.is_active in (True, 1)

    def test_create_team_name_too_long(self, captain_client):
        """이름 50자 초과 -> 422"""
        response = captain_client.post("/chinba/teams", json={
            "name": "A" * 51,
        })
        assert response.status_code == 422

    def test_create_team_empty_name(self, captain_client):
        """이름 비어있으면 -> 422"""
        response = captain_client.post("/chinba/teams", json={
            "name": "",
        })
        assert response.status_code == 422

    def test_create_team_optional_fields(self, captain_client):
        """description, category 없이 생성 가능"""
        response = captain_client.post("/chinba/teams", json={
            "name": "미니팀",
        })
        assert response.status_code == 201
        data = response.json()
        assert data["description"] is None
        assert data["category"] is None


# ===========================================================================
# 2. GET /chinba/teams — 내 팀 목록
# ===========================================================================

class TestListTeams:
    def test_list_teams_success(self, captain_client, team):
        """GET /chinba/teams -> 200"""
        response = captain_client.get("/chinba/teams")
        assert response.status_code == 200
        data = response.json()
        assert "teams" in data
        assert len(data["teams"]) >= 1
        item = data["teams"][0]
        assert item["id"] == team.id
        assert item["my_role"] == "captain"

    def test_list_teams_empty(self, captain_client, db, user_captain):
        """가입한 팀이 없으면 빈 리스트"""
        # user_captain은 아직 team fixture를 사용하지 않으므로 팀 없음
        # 팀 멤버십 삭제
        db.query(ChinbaTeamMember).filter(ChinbaTeamMember.user_id == user_captain.id).delete()
        db.commit()
        response = captain_client.get("/chinba/teams")
        assert response.status_code == 200
        assert response.json()["teams"] == []

    def test_list_teams_excludes_archived(self, captain_client, team, db):
        """archived 팀은 목록에 포함되지 않음"""
        team.status = "archived"
        db.commit()
        response = captain_client.get("/chinba/teams")
        assert response.status_code == 200
        team_ids = [t["id"] for t in response.json()["teams"]]
        assert team.id not in team_ids


# ===========================================================================
# 3. GET /chinba/teams/{team_id} — 팀 상세
# ===========================================================================

class TestGetTeamDetail:
    def test_get_detail_captain(self, captain_client, team):
        """팀장은 invite_code 볼 수 있음"""
        response = captain_client.get(f"/chinba/teams/{team.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == team.id
        assert data["invite_code"] is not None
        assert data["my_role"] == "captain"

    def test_get_detail_member_no_invite_code(self, member_client, team_with_members):
        """일반 팀원은 invite_code 볼 수 없음"""
        response = member_client.get(f"/chinba/teams/{team_with_members.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["invite_code"] is None
        assert data["my_role"] == "member"

    def test_get_detail_executive_sees_invite_code(self, executive_client, team_with_members):
        """임원은 invite_code 볼 수 있음"""
        response = executive_client.get(f"/chinba/teams/{team_with_members.id}")
        assert response.status_code == 200
        assert response.json()["invite_code"] is not None

    def test_get_detail_nonmember_forbidden(self, db, monkeypatch):
        """멤버가 아닌 사용자 -> 403"""
        from app.tests.conftest import _make_team_client
        outsider = User(id=99, email="outsider@test.com", nickname="테스트", password_hash="x")
        db.add(outsider)
        db.commit()
        # 팀 생성 (outsider는 멤버가 아님)
        creator = User(id=98, email="creator@test.com", nickname="테스트", password_hash="x")
        db.add(creator)
        db.commit()
        t = ChinbaTeam(name="비밀팀", creator_id=creator.id, invite_code="secret11", member_count=1, status="active")
        db.add(t)
        db.flush()
        db.add(ChinbaTeamMember(team_id=t.id, user_id=creator.id, role="captain"))
        db.add(ChinbaTeamInvitation(team_id=t.id, invite_code="secret11", created_by=creator.id))
        db.commit()

        client = _make_team_client(db, outsider, monkeypatch)
        response = client.get(f"/chinba/teams/{t.id}")
        assert response.status_code == 403

    def test_get_detail_not_found(self, captain_client):
        """존재하지 않는 팀 -> 404"""
        response = captain_client.get("/chinba/teams/99999")
        assert response.status_code == 404


# ===========================================================================
# 4. PATCH /chinba/teams/{team_id} — 팀 정보 수정
# ===========================================================================

class TestUpdateTeam:
    def test_update_team_captain(self, captain_client, team):
        """팀장이 팀 이름 수정"""
        response = captain_client.patch(f"/chinba/teams/{team.id}", json={
            "name": "변경된이름",
        })
        assert response.status_code == 200
        assert response.json()["name"] == "변경된이름"

    def test_update_team_executive(self, executive_client, team_with_members):
        """임원이 수정 가능"""
        response = executive_client.patch(f"/chinba/teams/{team_with_members.id}", json={
            "description": "새 설명",
        })
        assert response.status_code == 200
        assert response.json()["description"] == "새 설명"

    def test_update_team_member_forbidden(self, member_client, team_with_members):
        """일반 팀원 -> 403"""
        response = member_client.patch(f"/chinba/teams/{team_with_members.id}", json={
            "name": "변경불가",
        })
        assert response.status_code == 403

    def test_update_team_partial(self, captain_client, team, db):
        """부분 업데이트: description만 변경해도 name은 유지"""
        original_name = team.name
        response = captain_client.patch(f"/chinba/teams/{team.id}", json={
            "description": "부분설명",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == original_name
        assert data["description"] == "부분설명"


# ===========================================================================
# 5. DELETE /chinba/teams/{team_id} — 팀 삭제 (soft delete)
# ===========================================================================

class TestDeleteTeam:
    def test_delete_team_captain(self, captain_client, team, db):
        """팀장이 삭제 -> archived"""
        response = captain_client.delete(f"/chinba/teams/{team.id}")
        assert response.status_code == 200
        db.refresh(team)
        assert team.status == "archived"

    def test_delete_team_deactivates_invitations(self, captain_client, team, db):
        """삭제 시 초대 비활성화"""
        captain_client.delete(f"/chinba/teams/{team.id}")
        invitations = db.query(ChinbaTeamInvitation).filter(
            ChinbaTeamInvitation.team_id == team.id,
        ).all()
        for inv in invitations:
            assert inv.is_active in (False, 0)

    def test_delete_team_executive_forbidden(self, executive_client, team_with_members):
        """임원 -> 403"""
        response = executive_client.delete(f"/chinba/teams/{team_with_members.id}")
        assert response.status_code == 403

    def test_delete_team_member_forbidden(self, member_client, team_with_members):
        """일반 팀원 -> 403"""
        response = member_client.delete(f"/chinba/teams/{team_with_members.id}")
        assert response.status_code == 403


# ===========================================================================
# 6. GET /chinba/teams/{team_id}/members — 팀 멤버 목록
# ===========================================================================

class TestListMembers:
    def test_list_members_success(self, captain_client, team_with_members):
        """멤버 목록 조회"""
        response = captain_client.get(f"/chinba/teams/{team_with_members.id}/members")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        roles = [m["role"] for m in data["members"]]
        assert "captain" in roles
        assert "executive" in roles
        assert "member" in roles

    def test_list_members_with_role_filter(self, captain_client, team_with_members):
        """역할 필터"""
        response = captain_client.get(f"/chinba/teams/{team_with_members.id}/members?role=executive")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["members"][0]["role"] == "executive"

    def test_list_members_includes_user_info(self, captain_client, team_with_members):
        """멤버 목록에 닉네임 포함"""
        response = captain_client.get(f"/chinba/teams/{team_with_members.id}/members")
        assert response.status_code == 200
        nicknames = [m["nickname"] for m in response.json()["members"]]
        assert "팀장" in nicknames


# ===========================================================================
# 7. PATCH /chinba/teams/{team_id}/members/{member_id}/role — 역할 변경
# ===========================================================================

class TestChangeRole:
    def test_change_role_success(self, captain_client, team_with_members, db):
        """팀장이 팀원 역할 변경"""
        regular = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.role == "member",
        ).first()
        response = captain_client.patch(
            f"/chinba/teams/{team_with_members.id}/members/{regular.id}/role",
            json={"role": "executive"},
        )
        assert response.status_code == 200
        db.refresh(regular)
        assert regular.role == "executive"

    def test_change_role_non_captain_forbidden(self, executive_client, team_with_members, db):
        """임원이 역할 변경 시도 -> 403"""
        regular = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.role == "member",
        ).first()
        response = executive_client.patch(
            f"/chinba/teams/{team_with_members.id}/members/{regular.id}/role",
            json={"role": "executive"},
        )
        assert response.status_code == 403

    def test_change_own_role_rejected(self, captain_client, team_with_members, db, user_captain):
        """자신의 역할 변경 불가"""
        captain_member = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        response = captain_client.patch(
            f"/chinba/teams/{team_with_members.id}/members/{captain_member.id}/role",
            json={"role": "member"},
        )
        assert response.status_code == 400

    def test_change_to_captain_rejected(self, captain_client, team_with_members, db):
        """captain 역할로 변경 불가 (위임 API 사용)"""
        regular = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.role == "member",
        ).first()
        response = captain_client.patch(
            f"/chinba/teams/{team_with_members.id}/members/{regular.id}/role",
            json={"role": "captain"},
        )
        assert response.status_code == 422  # pydantic pattern validation

    def test_change_role_member_not_found(self, captain_client, team_with_members):
        """존재하지 않는 멤버 -> 404"""
        response = captain_client.patch(
            f"/chinba/teams/{team_with_members.id}/members/99999/role",
            json={"role": "executive"},
        )
        assert response.status_code == 404


# ===========================================================================
# 8. POST /chinba/teams/{team_id}/captain-transfer — 팀장 위임
# ===========================================================================

class TestCaptainTransfer:
    def test_transfer_success(self, captain_client, team_with_members, db, user_captain, user_executive):
        """팀장 위임 성공"""
        exec_member = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_executive.id,
        ).first()
        response = captain_client.post(
            f"/chinba/teams/{team_with_members.id}/captain-transfer",
            json={"new_captain_member_id": exec_member.id},
        )
        assert response.status_code == 200

        db.refresh(exec_member)
        assert exec_member.role == "captain"

        old_captain = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        assert old_captain.role == "executive"

    def test_transfer_to_self_rejected(self, captain_client, team_with_members, db, user_captain):
        """자기 자신에게 위임 불가"""
        captain_member = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        response = captain_client.post(
            f"/chinba/teams/{team_with_members.id}/captain-transfer",
            json={"new_captain_member_id": captain_member.id},
        )
        assert response.status_code == 400

    def test_transfer_non_captain_forbidden(self, executive_client, team_with_members, db, user_member):
        """임원이 위임 시도 -> 403"""
        member_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_member.id,
        ).first()
        response = executive_client.post(
            f"/chinba/teams/{team_with_members.id}/captain-transfer",
            json={"new_captain_member_id": member_rec.id},
        )
        assert response.status_code == 403

    def test_transfer_target_not_found(self, captain_client, team_with_members):
        """존재하지 않는 멤버 -> 404"""
        response = captain_client.post(
            f"/chinba/teams/{team_with_members.id}/captain-transfer",
            json={"new_captain_member_id": 99999},
        )
        assert response.status_code == 404


# ===========================================================================
# 9. DELETE /chinba/teams/{team_id}/members/{member_id} — 멤버 제거
# ===========================================================================

class TestRemoveMember:
    def test_captain_removes_member(self, captain_client, team_with_members, db, user_member):
        """팀장이 팀원 제거"""
        member_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_member.id,
        ).first()
        response = captain_client.delete(
            f"/chinba/teams/{team_with_members.id}/members/{member_rec.id}"
        )
        assert response.status_code == 200
        db.refresh(team_with_members)
        assert team_with_members.member_count == 2

    def test_captain_removes_executive(self, captain_client, team_with_members, db, user_executive):
        """팀장이 임원 제거"""
        exec_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_executive.id,
        ).first()
        response = captain_client.delete(
            f"/chinba/teams/{team_with_members.id}/members/{exec_rec.id}"
        )
        assert response.status_code == 200

    def test_executive_removes_member(self, executive_client, team_with_members, db, user_member):
        """임원이 일반 팀원 제거"""
        member_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_member.id,
        ).first()
        response = executive_client.delete(
            f"/chinba/teams/{team_with_members.id}/members/{member_rec.id}"
        )
        assert response.status_code == 200

    def test_executive_cannot_remove_executive(self, db, team_with_members, monkeypatch, user_executive):
        """임원은 다른 임원 제거 불가"""
        from app.tests.conftest import _make_team_client
        # 두 번째 임원 추가
        user_exec2 = User(id=21, email="exec2@test.com", nickname="테스트", password_hash="x")
        db.add(user_exec2)
        db.commit()
        exec2_member = ChinbaTeamMember(team_id=team_with_members.id, user_id=user_exec2.id, role="executive")
        db.add(exec2_member)
        db.commit()

        client = _make_team_client(db, user_executive, monkeypatch)
        response = client.delete(
            f"/chinba/teams/{team_with_members.id}/members/{exec2_member.id}"
        )
        assert response.status_code == 403

    def test_cannot_remove_captain(self, captain_client, team_with_members, db, user_captain):
        """팀장 제거 불가"""
        captain_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        response = captain_client.delete(
            f"/chinba/teams/{team_with_members.id}/members/{captain_rec.id}"
        )
        assert response.status_code == 400

    def test_member_cannot_remove(self, member_client, team_with_members, db, user_executive):
        """일반 팀원은 제거 불가"""
        exec_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_executive.id,
        ).first()
        response = member_client.delete(
            f"/chinba/teams/{team_with_members.id}/members/{exec_rec.id}"
        )
        assert response.status_code == 403


# ===========================================================================
# 10. DELETE /chinba/teams/{team_id}/members/me — 팀 탈퇴
# ===========================================================================

class TestLeaveTeam:
    def test_member_leaves(self, member_client, team_with_members, db, user_member):
        """일반 팀원 탈퇴"""
        response = member_client.delete(f"/chinba/teams/{team_with_members.id}/members/me")
        assert response.status_code == 200
        remaining = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_member.id,
        ).first()
        assert remaining is None
        db.refresh(team_with_members)
        assert team_with_members.member_count == 2

    def test_captain_leaves_succession_to_executive(self, captain_client, team_with_members, db, user_captain, user_executive):
        """팀장 탈퇴 -> 임원 승계"""
        response = captain_client.delete(f"/chinba/teams/{team_with_members.id}/members/me")
        assert response.status_code == 200

        # 임원이 새 팀장
        exec_member = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.user_id == user_executive.id,
        ).first()
        assert exec_member.role == "captain"

    def test_captain_leaves_succession_to_member(self, db, monkeypatch, user_captain):
        """팀장 탈퇴 (임원 없음) -> 가장 오래된 팀원 승계"""
        from app.tests.conftest import _make_team_client
        # 임원 없는 팀 생성
        regular_user = User(id=40, email="regular40@test.com", nickname="테스트", password_hash="x")
        db.add(regular_user)
        db.commit()
        t = ChinbaTeam(name="승계팀", creator_id=user_captain.id, invite_code="succ1234", member_count=2, status="active")
        db.add(t)
        db.flush()
        db.add(ChinbaTeamMember(team_id=t.id, user_id=user_captain.id, role="captain"))
        db.add(ChinbaTeamMember(team_id=t.id, user_id=regular_user.id, role="member"))
        db.add(ChinbaTeamInvitation(team_id=t.id, invite_code="succ1234", created_by=user_captain.id))
        db.commit()

        client = _make_team_client(db, user_captain, monkeypatch)
        response = client.delete(f"/chinba/teams/{t.id}/members/me")
        assert response.status_code == 200

        new_captain = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == t.id,
            ChinbaTeamMember.user_id == regular_user.id,
        ).first()
        assert new_captain.role == "captain"

    def test_last_member_leaves_archives_team(self, db, monkeypatch, user_captain):
        """마지막 멤버 탈퇴 -> 팀 아카이브"""
        from app.tests.conftest import _make_team_client
        t = ChinbaTeam(name="홀로팀", creator_id=user_captain.id, invite_code="solo1234", member_count=1, status="active")
        db.add(t)
        db.flush()
        db.add(ChinbaTeamMember(team_id=t.id, user_id=user_captain.id, role="captain"))
        db.add(ChinbaTeamInvitation(team_id=t.id, invite_code="solo1234", created_by=user_captain.id))
        db.commit()

        client = _make_team_client(db, user_captain, monkeypatch)
        response = client.delete(f"/chinba/teams/{t.id}/members/me")
        assert response.status_code == 200
        db.refresh(t)
        assert t.status == "archived"
        assert t.member_count == 0


# ===========================================================================
# 11. POST /chinba/teams/join — 초대 코드로 가입
# ===========================================================================

class TestJoinTeam:
    def test_join_success(self, db, team, monkeypatch, user_member):
        """정상 가입"""
        from app.tests.conftest import _make_team_client
        client = _make_team_client(db, user_member, monkeypatch)
        response = client.post("/chinba/teams/join", json={"invite_code": "test1234"})
        assert response.status_code == 200
        data = response.json()
        assert data["team_id"] == team.id
        assert data["my_role"] == "member"
        db.refresh(team)
        assert team.member_count == 2

    def test_join_invalid_code(self, captain_client):
        """잘못된 초대 코드 -> 404"""
        response = captain_client.post("/chinba/teams/join", json={"invite_code": "invalid1"})
        assert response.status_code == 404

    def test_join_already_member(self, captain_client, team):
        """이미 멤버 -> 409"""
        response = captain_client.post("/chinba/teams/join", json={"invite_code": "test1234"})
        assert response.status_code == 409


# ===========================================================================
# 12. GET /chinba/teams/{team_id}/invitations — 초대 목록
# ===========================================================================

class TestGetInvitations:
    def test_captain_gets_invitations(self, captain_client, team):
        """팀장이 초대 목록 조회"""
        response = captain_client.get(f"/chinba/teams/{team.id}/invitations")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        assert data[0]["invite_code"] == "test1234"

    def test_executive_gets_invitations(self, executive_client, team_with_members):
        """임원이 초대 목록 조회"""
        response = executive_client.get(f"/chinba/teams/{team_with_members.id}/invitations")
        assert response.status_code == 200

    def test_member_forbidden(self, member_client, team_with_members):
        """일반 팀원 -> 403"""
        response = member_client.get(f"/chinba/teams/{team_with_members.id}/invitations")
        assert response.status_code == 403


# ===========================================================================
# 13. POST /chinba/teams/{team_id}/invitations/regenerate — 초대 코드 재생성
# ===========================================================================

class TestRegenerateInviteCode:
    def test_regenerate_success(self, captain_client, team, db):
        """팀장이 초대 코드 재생성"""
        old_code = team.invite_code
        response = captain_client.post(f"/chinba/teams/{team.id}/invitations/regenerate")
        assert response.status_code == 200
        data = response.json()
        assert data["invite_code"] != old_code
        assert data["is_active"] is True

        # 기존 초대 비활성화 확인
        old_inv = db.query(ChinbaTeamInvitation).filter(
            ChinbaTeamInvitation.invite_code == old_code,
        ).first()
        assert old_inv.is_active in (False, 0)

        # 팀 invite_code 업데이트 확인
        db.refresh(team)
        assert team.invite_code == data["invite_code"]

    def test_regenerate_executive_forbidden(self, executive_client, team_with_members):
        """임원 -> 403"""
        response = executive_client.post(f"/chinba/teams/{team_with_members.id}/invitations/regenerate")
        assert response.status_code == 403

    def test_regenerate_member_forbidden(self, member_client, team_with_members):
        """일반 팀원 -> 403"""
        response = member_client.post(f"/chinba/teams/{team_with_members.id}/invitations/regenerate")
        assert response.status_code == 403


# ===========================================================================
# 14. 부회장(vice_captain) 권한
# ===========================================================================

class TestViceCaptainLeaderActions:
    """구 captain 전용 동작을 부회장이 수행"""

    def test_vice_captain_deletes_team(self, vice_captain_client, team_with_vice_captain, db):
        """부회장이 팀 삭제 -> archived"""
        response = vice_captain_client.delete(f"/chinba/teams/{team_with_vice_captain.id}")
        assert response.status_code == 200
        db.refresh(team_with_vice_captain)
        assert team_with_vice_captain.status == "archived"

    def test_vice_captain_changes_member_role(self, vice_captain_client, team_with_vice_captain, db):
        """부회장이 팀원 역할 변경"""
        regular = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.role == "member",
        ).first()
        response = vice_captain_client.patch(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{regular.id}/role",
            json={"role": "executive"},
        )
        assert response.status_code == 200
        db.refresh(regular)
        assert regular.role == "executive"

    def test_vice_captain_regenerates_invite_code(self, vice_captain_client, team_with_vice_captain, db):
        """부회장이 초대 코드 재생성"""
        old_code = team_with_vice_captain.invite_code
        response = vice_captain_client.post(
            f"/chinba/teams/{team_with_vice_captain.id}/invitations/regenerate"
        )
        assert response.status_code == 200
        db.refresh(team_with_vice_captain)
        assert team_with_vice_captain.invite_code != old_code

    def test_vice_captain_updates_team(self, vice_captain_client, team_with_vice_captain):
        """부회장이 팀 정보 수정"""
        response = vice_captain_client.patch(
            f"/chinba/teams/{team_with_vice_captain.id}",
            json={"description": "부회장 수정"},
        )
        assert response.status_code == 200
        assert response.json()["description"] == "부회장 수정"

    def test_vice_captain_sees_invite_code(self, vice_captain_client, team_with_vice_captain):
        """부회장은 invite_code 볼 수 있음"""
        response = vice_captain_client.get(f"/chinba/teams/{team_with_vice_captain.id}")
        assert response.status_code == 200
        assert response.json()["invite_code"] is not None


class TestViceCaptainCannotTouchCaptain:
    """부회장도 회장은 변경·강퇴 불가"""

    def test_vice_captain_cannot_change_captain_role(
        self, vice_captain_client, team_with_vice_captain, db, user_captain
    ):
        """부회장이 회장 역할 변경 시도 -> 400"""
        captain_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        response = vice_captain_client.patch(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{captain_rec.id}/role",
            json={"role": "member"},
        )
        assert response.status_code == 400

    def test_vice_captain_cannot_remove_captain(
        self, vice_captain_client, team_with_vice_captain, db, user_captain
    ):
        """부회장이 회장 제거 시도 -> 400"""
        captain_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        response = vice_captain_client.delete(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{captain_rec.id}"
        )
        assert response.status_code == 400


class TestViceCaptainTransfer:
    """위임 개시는 회장 전용, 부회장은 대상만 가능"""

    def test_vice_captain_cannot_initiate_transfer(
        self, vice_captain_client, team_with_vice_captain, db, user_member
    ):
        """부회장이 위임 시도 -> 403"""
        member_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_member.id,
        ).first()
        response = vice_captain_client.post(
            f"/chinba/teams/{team_with_vice_captain.id}/captain-transfer",
            json={"new_captain_member_id": member_rec.id},
        )
        assert response.status_code == 403

    def test_captain_transfers_to_vice_captain(
        self, captain_client, team_with_vice_captain, db, user_captain, user_vice_captain
    ):
        """회장이 부회장에게 위임 -> 대상 captain, 전 회장 executive"""
        vice_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_vice_captain.id,
        ).first()
        response = captain_client.post(
            f"/chinba/teams/{team_with_vice_captain.id}/captain-transfer",
            json={"new_captain_member_id": vice_rec.id},
        )
        assert response.status_code == 200

        db.refresh(vice_rec)
        assert vice_rec.role == "captain"

        old_captain = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_captain.id,
        ).first()
        assert old_captain.role == "executive"


class TestViceCaptainSuccession:
    """회장 탈퇴 승계: vice_captain -> executive -> 최고참"""

    def test_captain_leaves_vice_captain_succeeds(
        self, captain_client, team_with_vice_captain, db, user_vice_captain, user_executive
    ):
        """회장 탈퇴 -> 임원보다 부회장이 우선 승계"""
        response = captain_client.delete(f"/chinba/teams/{team_with_vice_captain.id}/members/me")
        assert response.status_code == 200

        vice_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_vice_captain.id,
        ).first()
        assert vice_rec.role == "captain"

        exec_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_executive.id,
        ).first()
        assert exec_rec.role == "executive"

    def test_captain_leaves_earliest_vice_captain_succeeds(self, db, monkeypatch, user_captain):
        """부회장 2명이면 joined_at 빠른 쪽이 승계"""
        from app.tests.conftest import _make_team_client
        vice1 = User(id=61, email="vice1@test.com", nickname="테스트", password_hash="x")
        vice2 = User(id=62, email="vice2@test.com", nickname="테스트", password_hash="x")
        db.add_all([vice1, vice2])
        db.commit()

        now = get_kst_now()
        t = ChinbaTeam(name="부회장팀", creator_id=user_captain.id, invite_code="vice1234", member_count=3, status="active")
        db.add(t)
        db.flush()
        db.add(ChinbaTeamMember(
            team_id=t.id, user_id=user_captain.id, role="captain", joined_at=now - timedelta(days=3)
        ))
        m1 = ChinbaTeamMember(
            team_id=t.id, user_id=vice1.id, role="vice_captain", joined_at=now - timedelta(days=2)
        )
        m2 = ChinbaTeamMember(
            team_id=t.id, user_id=vice2.id, role="vice_captain", joined_at=now - timedelta(days=1)
        )
        db.add_all([m1, m2])
        db.add(ChinbaTeamInvitation(team_id=t.id, invite_code="vice1234", created_by=user_captain.id))
        db.commit()

        client = _make_team_client(db, user_captain, monkeypatch)
        response = client.delete(f"/chinba/teams/{t.id}/members/me")
        assert response.status_code == 200

        db.refresh(m1)
        db.refresh(m2)
        assert m1.role == "captain"
        assert m2.role == "vice_captain"


class TestViceCaptainAppointment:
    """부회장 임명 — 정원 제한 없음"""

    def test_appoint_vice_captain(self, captain_client, team_with_members, db):
        """role='vice_captain' 임명 -> 200"""
        regular = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_members.id,
            ChinbaTeamMember.role == "member",
        ).first()
        response = captain_client.patch(
            f"/chinba/teams/{team_with_members.id}/members/{regular.id}/role",
            json={"role": "vice_captain"},
        )
        assert response.status_code == 200
        db.refresh(regular)
        assert regular.role == "vice_captain"

    def test_multiple_vice_captains_allowed(self, captain_client, team_with_vice_captain, db):
        """부회장 여러 명 동시 존재 허용"""
        for role in ("executive", "member"):
            rec = db.query(ChinbaTeamMember).filter(
                ChinbaTeamMember.team_id == team_with_vice_captain.id,
                ChinbaTeamMember.role == role,
            ).first()
            response = captain_client.patch(
                f"/chinba/teams/{team_with_vice_captain.id}/members/{rec.id}/role",
                json={"role": "vice_captain"},
            )
            assert response.status_code == 200

        vice_count = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.role == "vice_captain",
        ).count()
        assert vice_count == 3

    def test_appoint_captain_still_rejected(self, captain_client, team_with_vice_captain, db):
        """role='captain'은 여전히 422"""
        regular = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.role == "member",
        ).first()
        response = captain_client.patch(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{regular.id}/role",
            json={"role": "captain"},
        )
        assert response.status_code == 422


class TestViceCaptainKickMatrix:
    """강퇴 매트릭스: vice는 vice·executive 가능, executive는 vice 불가"""

    def test_vice_captain_removes_vice_captain(
        self, db, team_with_vice_captain, monkeypatch, user_vice_captain
    ):
        """부회장이 다른 부회장 강퇴 -> 200"""
        from app.tests.conftest import _make_team_client
        vice2_user = User(id=16, email="vice2nd@test.com", nickname="테스트", password_hash="x")
        db.add(vice2_user)
        db.commit()
        vice2_rec = ChinbaTeamMember(
            team_id=team_with_vice_captain.id, user_id=vice2_user.id, role="vice_captain"
        )
        db.add(vice2_rec)
        db.commit()

        client = _make_team_client(db, user_vice_captain, monkeypatch)
        response = client.delete(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{vice2_rec.id}"
        )
        assert response.status_code == 200

    def test_vice_captain_removes_executive(
        self, vice_captain_client, team_with_vice_captain, db, user_executive
    ):
        """부회장이 임원 강퇴 -> 200"""
        exec_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_executive.id,
        ).first()
        response = vice_captain_client.delete(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{exec_rec.id}"
        )
        assert response.status_code == 200

    def test_executive_cannot_remove_vice_captain(
        self, executive_client, team_with_vice_captain, db, user_vice_captain
    ):
        """임원이 부회장 강퇴 시도 -> 403"""
        vice_rec = db.query(ChinbaTeamMember).filter(
            ChinbaTeamMember.team_id == team_with_vice_captain.id,
            ChinbaTeamMember.user_id == user_vice_captain.id,
        ).first()
        response = executive_client.delete(
            f"/chinba/teams/{team_with_vice_captain.id}/members/{vice_rec.id}"
        )
        assert response.status_code == 403


class TestViceCaptainListSort:
    def test_members_sorted_captain_vice_executive_member(self, captain_client, team_with_vice_captain):
        """멤버 목록 정렬: captain -> vice_captain -> executive -> member"""
        response = captain_client.get(f"/chinba/teams/{team_with_vice_captain.id}/members")
        assert response.status_code == 200
        roles = [m["role"] for m in response.json()["members"]]
        assert roles == ["captain", "vice_captain", "executive", "member"]
