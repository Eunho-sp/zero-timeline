import type { TeamRole } from '@/_types/team';

export function canEditTeam(role: TeamRole): boolean {
  return role === 'captain' || role === 'vice_captain' || role === 'executive';
}

export function canDeleteTeam(role: TeamRole): boolean {
  return role === 'captain' || role === 'vice_captain';
}

export function canRemoveMember(currentRole: TeamRole, targetRole: TeamRole): boolean {
  if (currentRole === 'captain' || currentRole === 'vice_captain') return targetRole !== 'captain';
  if (currentRole === 'executive') return targetRole === 'member';
  return false;
}

export function canChangeRole(role: TeamRole): boolean {
  return role === 'captain' || role === 'vice_captain';
}

export function canChangeRoleOf(myRole: TeamRole, targetRole: TeamRole): boolean {
  return canChangeRole(myRole) && targetRole !== 'captain';
}

export function canViewInvitation(role: TeamRole): boolean {
  return role === 'captain' || role === 'vice_captain' || role === 'executive';
}

export function canRegenerateInvitation(role: TeamRole): boolean {
  return role === 'captain' || role === 'vice_captain';
}

export function canTransferCaptain(role: TeamRole): boolean {
  return role === 'captain';
}

// 구독 안내 버튼은 회장·부회장에게만 보인다
export function canManageSubscription(role: TeamRole): boolean {
  return role === 'captain' || role === 'vice_captain';
}
