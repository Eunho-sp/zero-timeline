"""
동아리(팀) 라우터. Prefix: /chinba/teams

알리미 app/routers/teams.py 에서 가져와 구독·유료 기능 관련 코드를 제거했다.
역할 계급: captain(회장) > vice_captain(부회장) > executive(운영진) > member.
"""
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case
from sqlalchemy.orm import Session

from ..constants.team_roles import (
    LEADER_ROLES,
    MANAGER_ROLES,
    ROLE_CAPTAIN,
    ROLE_VICE_CAPTAIN,
    ROLE_EXECUTIVE,
)
from ..databases import get_db
from ..databases.models import (
    ChinbaTeam,
    ChinbaTeamMember,
    ChinbaTeamInvitation,
    User,
)
from ..databases.schemas import (
    TeamCreate,
    TeamResponse,
    TeamListItem,
    TeamListResponse,
    TeamDetailResponse,
    TeamUpdate,
    TeamMemberResponse,
    TeamMemberListResponse,
    RoleChangeRequest,
    CaptainTransferRequest,
    JoinTeamRequest,
    JoinTeamResponse,
    InvitationResponse,
)
from ..services.auth import get_current_user

router = APIRouter(prefix="/chinba/teams", tags=["teams"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_team_member(db: Session, team_id: int, user_id: int) -> Optional[ChinbaTeamMember]:
    """팀 멤버 레코드 조회 (없으면 None)"""
    return (
        db.query(ChinbaTeamMember)
        .filter(ChinbaTeamMember.team_id == team_id, ChinbaTeamMember.user_id == user_id)
        .first()
    )


def _require_role(member: Optional[ChinbaTeamMember], roles: list[str]) -> ChinbaTeamMember:
    """멤버 존재 여부 + 역할 검증. 실패 시 403 raise."""
    if member is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="팀 멤버가 아닙니다")
    if member.role not in roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="권한이 없습니다")
    return member


# ---------------------------------------------------------------------------
# 1. POST /teams — 팀 생성
# ---------------------------------------------------------------------------

@router.post("", status_code=status.HTTP_201_CREATED, response_model=TeamResponse)
async def create_team(
    body: TeamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invite_code = secrets.token_urlsafe(6)  # 8 chars

    team = ChinbaTeam(
        name=body.name,
        description=body.description,
        category=body.category,
        creator_id=current_user.id,
        invite_code=invite_code,
        member_count=1,
        status="active",
    )
    db.add(team)
    db.flush()

    # 팀장 멤버 생성
    captain = ChinbaTeamMember(
        team_id=team.id,
        user_id=current_user.id,
        role="captain",
    )
    db.add(captain)

    # 초대 링크 생성
    invitation = ChinbaTeamInvitation(
        team_id=team.id,
        invite_code=invite_code,
        created_by=current_user.id,
    )
    db.add(invitation)

    db.commit()
    db.refresh(team)

    return TeamResponse(
        id=team.id,
        name=team.name,
        description=team.description,
        category=team.category,
        invite_code=team.invite_code,
        member_count=team.member_count,
        my_role="captain",
        status=team.status,
        created_at=team.created_at,
    )


# ---------------------------------------------------------------------------
# 2. GET /teams — 내 팀 목록
# ---------------------------------------------------------------------------

@router.get("", response_model=TeamListResponse)
async def list_teams(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    memberships = (
        db.query(ChinbaTeamMember)
        .filter(ChinbaTeamMember.user_id == current_user.id)
        .all()
    )

    team_ids = [m.team_id for m in memberships]
    if not team_ids:
        return TeamListResponse(teams=[])

    role_map = {m.team_id: m.role for m in memberships}

    teams = (
        db.query(ChinbaTeam)
        .filter(ChinbaTeam.id.in_(team_ids), ChinbaTeam.status == "active")
        .order_by(ChinbaTeam.created_at.desc())
        .all()
    )

    items = []
    for t in teams:
        items.append(TeamListItem(
            id=t.id,
            name=t.name,
            category=t.category,
            member_count=t.member_count,
            my_role=role_map[t.id],
            status=t.status,
            created_at=t.created_at,
        ))

    return TeamListResponse(teams=items)


# ---------------------------------------------------------------------------
# 3. GET /teams/{team_id} — 팀 상세
# ---------------------------------------------------------------------------

@router.get("/{team_id}", response_model=TeamDetailResponse)
async def get_team_detail(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    if not team:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    member = _get_team_member(db, team_id, current_user.id)
    if member is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="팀 멤버가 아닙니다")

    # invite_code: 운영진(captain/vice_captain/executive)만
    invite_code = team.invite_code if member.role in MANAGER_ROLES else None

    return TeamDetailResponse(
        id=team.id,
        name=team.name,
        description=team.description,
        category=team.category,
        member_count=team.member_count,
        my_role=member.role,
        invite_code=invite_code,
        status=team.status,
        created_at=team.created_at,
    )


# ---------------------------------------------------------------------------
# 4. PATCH /teams/{team_id} — 팀 정보 수정
# ---------------------------------------------------------------------------

@router.patch("/{team_id}", response_model=TeamDetailResponse)
async def update_team(
    team_id: int,
    body: TeamUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    if not team:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    member = _get_team_member(db, team_id, current_user.id)
    _require_role(member, MANAGER_ROLES)

    if body.name is not None:
        team.name = body.name
    if body.description is not None:
        team.description = body.description
    if body.category is not None:
        team.category = body.category

    db.commit()
    db.refresh(team)

    invite_code = team.invite_code if member.role in MANAGER_ROLES else None

    return TeamDetailResponse(
        id=team.id,
        name=team.name,
        description=team.description,
        category=team.category,
        member_count=team.member_count,
        my_role=member.role,
        invite_code=invite_code,
        status=team.status,
        created_at=team.created_at,
    )


# ---------------------------------------------------------------------------
# 5. DELETE /teams/{team_id} — 팀 삭제 (soft delete)
# ---------------------------------------------------------------------------

@router.delete("/{team_id}")
async def delete_team(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    if not team:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    member = _get_team_member(db, team_id, current_user.id)
    _require_role(member, LEADER_ROLES)

    team.status = "archived"

    # 모든 초대 비활성화
    db.query(ChinbaTeamInvitation).filter(
        ChinbaTeamInvitation.team_id == team_id,
        ChinbaTeamInvitation.is_active == True,
    ).update({"is_active": False})

    db.commit()
    return {"message": "팀이 삭제되었습니다"}


# ---------------------------------------------------------------------------
# 6. GET /teams/{team_id}/members — 팀 멤버 목록
# ---------------------------------------------------------------------------

@router.get("/{team_id}/members", response_model=TeamMemberListResponse)
async def list_members(
    team_id: int,
    role: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = _get_team_member(db, team_id, current_user.id)
    if member is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="팀 멤버가 아닙니다")

    query = db.query(ChinbaTeamMember).filter(ChinbaTeamMember.team_id == team_id)
    if role:
        query = query.filter(ChinbaTeamMember.role == role)
    role_order = case(
        (ChinbaTeamMember.role == ROLE_CAPTAIN, 0),
        (ChinbaTeamMember.role == ROLE_VICE_CAPTAIN, 1),
        (ChinbaTeamMember.role == ROLE_EXECUTIVE, 2),
        else_=3,
    )
    members = query.order_by(role_order, ChinbaTeamMember.joined_at.asc()).all()

    items = []
    for m in members:
        user = db.query(User).filter(User.id == m.user_id).first()
        items.append(TeamMemberResponse(
            id=m.id,
            user_id=m.user_id,
            nickname=user.nickname if user else None,
            role=m.role,
            joined_at=m.joined_at,
        ))

    return TeamMemberListResponse(members=items, total=len(items))


# ---------------------------------------------------------------------------
# 7. PATCH /teams/{team_id}/members/{member_id}/role — 역할 변경
# ---------------------------------------------------------------------------

@router.patch("/{team_id}/members/{member_id}/role")
async def change_member_role(
    team_id: int,
    member_id: int,
    body: RoleChangeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    me = _get_team_member(db, team_id, current_user.id)
    _require_role(me, LEADER_ROLES)

    target = db.query(ChinbaTeamMember).filter(
        ChinbaTeamMember.id == member_id,
        ChinbaTeamMember.team_id == team_id,
    ).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="멤버를 찾을 수 없습니다")

    # 자기 자신 역할 변경 불가
    if target.user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="자신의 역할은 변경할 수 없습니다")

    # 팀장 역할 변경 불가 (위임 API 사용)
    if target.role == "captain":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="팀장의 역할은 위임 API를 사용하세요")

    target.role = body.role
    db.commit()
    return {"message": f"역할이 {body.role}(으)로 변경되었습니다"}


# ---------------------------------------------------------------------------
# 8. POST /teams/{team_id}/captain-transfer — 팀장 위임
# ---------------------------------------------------------------------------

@router.post("/{team_id}/captain-transfer")
async def transfer_captain(
    team_id: int,
    body: CaptainTransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    me = _get_team_member(db, team_id, current_user.id)
    _require_role(me, [ROLE_CAPTAIN])

    target = db.query(ChinbaTeamMember).filter(
        ChinbaTeamMember.id == body.new_captain_member_id,
        ChinbaTeamMember.team_id == team_id,
    ).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="대상 멤버를 찾을 수 없습니다")

    if target.user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="자기 자신에게 위임할 수 없습니다")

    # atomic: 현재 팀장 -> executive, 대상 -> captain
    me.role = "executive"
    target.role = "captain"
    db.commit()
    return {"message": "팀장이 위임되었습니다"}


# ---------------------------------------------------------------------------
# 9. DELETE /teams/{team_id}/members/me — 팀 탈퇴
# NOTE: This route MUST be defined before /{team_id}/members/{member_id}
#       so FastAPI matches the literal "me" before the path parameter.
# ---------------------------------------------------------------------------

@router.delete("/{team_id}/members/me")
async def leave_team(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = _get_team_member(db, team_id, current_user.id)
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀 멤버가 아닙니다")

    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    if not team:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    if member.role == "captain":
        # 다른 멤버 조회
        other_members = (
            db.query(ChinbaTeamMember)
            .filter(
                ChinbaTeamMember.team_id == team_id,
                ChinbaTeamMember.user_id != current_user.id,
            )
            .order_by(ChinbaTeamMember.joined_at.asc())
            .all()
        )

        if not other_members:
            # 마지막 멤버: 팀 아카이브
            db.delete(member)
            team.member_count = 0
            team.status = "archived"
            db.commit()
            return {"message": "팀이 아카이브되었습니다"}

        # 승계: 부회장 우선, 그 다음 임원, 그 다음 최고참
        successor = None
        for role in (ROLE_VICE_CAPTAIN, ROLE_EXECUTIVE):
            for m in other_members:
                if m.role == role:
                    successor = m
                    break
            if successor:
                break
        if successor is None:
            successor = other_members[0]

        successor.role = "captain"

    db.delete(member)
    team.member_count = max(0, team.member_count - 1)
    db.commit()
    return {"message": "팀에서 탈퇴했습니다"}


# ---------------------------------------------------------------------------
# 10. DELETE /teams/{team_id}/members/{member_id} — 멤버 제거
# ---------------------------------------------------------------------------

@router.delete("/{team_id}/members/{member_id}")
async def remove_member(
    team_id: int,
    member_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    me = _get_team_member(db, team_id, current_user.id)
    _require_role(me, MANAGER_ROLES)

    target = db.query(ChinbaTeamMember).filter(
        ChinbaTeamMember.id == member_id,
        ChinbaTeamMember.team_id == team_id,
    ).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="멤버를 찾을 수 없습니다")

    # 팀장 제거 불가
    if target.role == "captain":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="팀장은 제거할 수 없습니다")

    # 임원은 부회장·다른 임원 제거 불가
    if me.role == ROLE_EXECUTIVE and target.role in (ROLE_VICE_CAPTAIN, ROLE_EXECUTIVE):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="임원은 부회장이나 다른 임원을 제거할 수 없습니다")

    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    db.delete(target)
    team.member_count = max(0, team.member_count - 1)
    db.commit()
    return {"message": "멤버가 제거되었습니다"}


# ---------------------------------------------------------------------------
# 11. POST /teams/join — 초대 코드로 팀 가입
# ---------------------------------------------------------------------------

@router.post("/join", response_model=JoinTeamResponse)
async def join_team(
    body: JoinTeamRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 초대 코드로 활성 초대 찾기
    invitation = (
        db.query(ChinbaTeamInvitation)
        .filter(
            ChinbaTeamInvitation.invite_code == body.invite_code,
            ChinbaTeamInvitation.is_active == True,
        )
        .first()
    )
    if not invitation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="유효하지 않은 초대 코드입니다")

    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == invitation.team_id).first()
    if not team or team.status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    # 이미 멤버인지 확인
    existing = _get_team_member(db, team.id, current_user.id)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="이미 팀 멤버입니다")

    new_member = ChinbaTeamMember(
        team_id=team.id,
        user_id=current_user.id,
        role="member",
    )
    db.add(new_member)
    team.member_count += 1

    db.commit()
    message = "팀에 가입했습니다"

    return JoinTeamResponse(
        team_id=team.id,
        team_name=team.name,
        my_role="member",
        message=message,
    )


# ---------------------------------------------------------------------------
# 12. GET /teams/{team_id}/invitations — 초대 목록
# ---------------------------------------------------------------------------

@router.get("/{team_id}/invitations", response_model=list[InvitationResponse])
async def list_invitations(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = _get_team_member(db, team_id, current_user.id)
    _require_role(member, MANAGER_ROLES)

    invitations = (
        db.query(ChinbaTeamInvitation)
        .filter(ChinbaTeamInvitation.team_id == team_id)
        .order_by(ChinbaTeamInvitation.created_at.desc())
        .all()
    )

    return [
        InvitationResponse(
            invite_code=inv.invite_code,
            is_active=inv.is_active if inv.is_active else False,
            created_at=inv.created_at,
            expires_at=inv.expires_at,
        )
        for inv in invitations
    ]


# ---------------------------------------------------------------------------
# 13. POST /teams/{team_id}/invitations/regenerate — 초대 코드 재생성
# ---------------------------------------------------------------------------

@router.post("/{team_id}/invitations/regenerate", response_model=InvitationResponse)
async def regenerate_invite_code(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    team = db.query(ChinbaTeam).filter(ChinbaTeam.id == team_id).first()
    if not team:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="팀을 찾을 수 없습니다")

    member = _get_team_member(db, team_id, current_user.id)
    _require_role(member, LEADER_ROLES)

    # 기존 초대 비활성화
    db.query(ChinbaTeamInvitation).filter(
        ChinbaTeamInvitation.team_id == team_id,
        ChinbaTeamInvitation.is_active == True,
    ).update({"is_active": False})

    # 새 초대 코드 생성
    new_code = secrets.token_urlsafe(6)
    new_invitation = ChinbaTeamInvitation(
        team_id=team_id,
        invite_code=new_code,
        created_by=current_user.id,
    )
    db.add(new_invitation)

    team.invite_code = new_code
    db.commit()
    db.refresh(new_invitation)

    return InvitationResponse(
        invite_code=new_invitation.invite_code,
        is_active=True,
        created_at=new_invitation.created_at,
        expires_at=new_invitation.expires_at,
    )
