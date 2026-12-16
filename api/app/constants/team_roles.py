"""
친바 팀 역할 상수

ChinbaTeamMember.role 값과 라우터 권한 게이트의 역할군을 코드 레벨에서 관리합니다.
계급: captain > vice_captain > executive > member.
"""

ROLE_CAPTAIN = "captain"
ROLE_VICE_CAPTAIN = "vice_captain"
ROLE_EXECUTIVE = "executive"
ROLE_MEMBER = "member"

# 회장급 게이트 (팀 삭제, 역할 변경, 초대코드 재생성)
LEADER_ROLES = [ROLE_CAPTAIN, ROLE_VICE_CAPTAIN]

# 운영진급 게이트 (팀 수정, 멤버 제거, 일정 관리)
MANAGER_ROLES = [ROLE_CAPTAIN, ROLE_VICE_CAPTAIN, ROLE_EXECUTIVE]
