export type TeamRole = 'captain' | 'vice_captain' | 'executive' | 'member'
export type TeamStatus = 'active' | 'archived'

export interface Team {
  id: number
  name: string
  description: string | null
  category: string | null
  invite_code: string | null
  member_count: number
  my_role: TeamRole
  status: TeamStatus
  created_at: string
}

export interface TeamListItem {
  id: number
  name: string
  category: string | null
  member_count: number
  my_role: TeamRole
  status: TeamStatus
  created_at: string
}

export interface TeamDetail {
  id: number
  name: string
  description: string | null
  category: string | null
  member_count: number
  my_role: TeamRole
  invite_code: string | null
  status: TeamStatus
  created_at: string
}

export interface TeamMember {
  id: number
  user_id: number
  nickname: string | null
  profile_image: string | null
  role: TeamRole
  joined_at: string
}

export interface TeamMemberListResponse {
  members: TeamMember[]
  total: number
}

export interface TeamCreateRequest {
  name: string
  description?: string
  category?: string
}

export interface TeamUpdateRequest {
  name?: string
  description?: string
  category?: string
}

export interface JoinTeamRequest {
  invite_code: string
}

export interface JoinTeamResponse {
  team_id: number
  team_name: string
  my_role: TeamRole
  message: string
}

export interface InvitationInfo {
  invite_code: string
  invite_url: string
  is_active: boolean
  created_at: string
  expires_at: string | null
}

export interface CaptainTransferRequest {
  new_captain_member_id: number
}

// ==================== Team Events Types ====================

export interface TeamEvent {
  event_id: string
  title: string
  dates: string[]
  status: string
  team_id: number
  total_participants: number
  submitted_count: number
  created_at: string
}

export interface TeamEventCreateRequest {
  title: string
  dates: string[]
}

export interface TeamEventListResponse {
  events: TeamEvent[]
  total: number
}

export interface TeamEventDetail {
  event_id: string
  title: string
  dates: string[]
  start_hour: number
  end_hour: number
  status: string
  creator_id: number
  creator_nickname: string | null
  team_id: number
  participants: {
    user_id: number
    nickname: string | null
    has_submitted: boolean
  }[]
  heatmap: {
    dt: string
    unavailable_count: number
    unavailable_members: string[]
  }[]
  recommended_times: {
    date: string
    start_time: string
    end_time: string
    available_count: number
    all_available: boolean
  }[]
  my_role: string
  created_at: string
}

export interface TimetableEntry {
  user_id: number
  nickname: string | null
  semester: string
  classes: {
    name: string
    professor: string | null
    location: string | null
    day: number
    start_time: string
    end_time: string
  }[]
}
