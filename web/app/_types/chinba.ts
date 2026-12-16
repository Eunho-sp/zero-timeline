export interface ChinbaParticipantInfo {
  user_id: number;
  nickname: string | null;
  has_submitted: boolean;
}

export interface ChinbaHeatmapSlot {
  dt: string; // ISO 8601
  unavailable_count: number;
  unavailable_members: string[];
}

export interface ChinbaRecommendedTime {
  date: string;
  start_time: string;
  end_time: string;
  available_count: number;
  all_available: boolean;
}

export interface ChinbaEventDetail {
  event_id: string;
  title: string;
  dates: string[];
  start_hour: number;
  end_hour: number;
  status: ChinbaEventStatus;
  creator_id: number;
  creator_nickname: string | null;
  participants: ChinbaParticipantInfo[];
  heatmap: ChinbaHeatmapSlot[];
  recommended_times: ChinbaRecommendedTime[];
  created_at: string;
  // 동아리(팀) 일정 여부 — 개인 친바는 null
  team_id: number | null;
  team_name: string | null;
  // false면 동아리 일정인데 아직 멤버가 아니라는 뜻 — participants·heatmap이 비어 오고
  // 가입 확인 화면(TeamJoinGate)을 띄운다
  is_team_member: boolean;
  // --- 확정 흐름 (신규) ---
  /** 내가 참여자인지 — 상세 조회만으로는 참여하지 않는다 */
  is_participant: boolean;
  /** 내가 확정·완료·취소할 수 있는지 (만든 사람 또는 동아리 운영진) */
  can_manage: boolean;
  confirmed_start: string | null;
  confirmed_end: string | null;
  attendances: ChinbaAttendanceInfo[];
}

export interface ChinbaEventTeamJoinResponse {
  team_id: number;
  team_name: string;
  my_role: string;
  already_member: boolean;
  message: string;
}

export interface ChinbaMyParticipation {
  has_submitted: boolean;
  unavailable_slots: string[];
}

/** 특정 참여자의 불가능 시간 — 전체 일정에서 참여자 클릭 시 개인 일정 강조용 */
export interface ChinbaParticipantUnavailability {
  user_id: number;
  nickname: string | null;
  has_submitted: boolean;
  unavailable_slots: string[];
}

export interface ChinbaEventListItem {
  event_id: string;
  title: string;
  dates: string[];
  status: ChinbaEventStatus;
  /** 동아리 일정이면 팀 id, 개인(동아리 없이 잡은) 일정이면 null */
  team_id: number | null;
  creator_id: number;
  creator_nickname: string | null;
  participant_count: number;
  submitted_count: number;
  my_submitted: boolean;
  confirmed_start: string | null;
  confirmed_end: string | null;
  created_at: string;
}

export interface ChinbaEventCreateRequest {
  title: string;
  dates: string[];
}

export interface ChinbaEventCreateResponse {
  event_id: string;
}

export interface ChinbaUnavailabilityUpdateRequest {
  unavailable_slots: string[];
}

// --- 확정 흐름 (신규) ---

/** active=모집중, confirmed=확정, completed=완료, cancelled=취소, expired=만료 */
export type ChinbaEventStatus = 'active' | 'confirmed' | 'completed' | 'cancelled' | 'expired';

export const CHINBA_STATUS_LABEL: Record<ChinbaEventStatus, string> = {
  active: '모집중',
  confirmed: '확정',
  completed: '완료',
  cancelled: '취소',
  expired: '만료',
};

/** 확정 시점의 참석 가능 여부 (null = 불가 시간을 제출하지 않음) */
export interface ChinbaAttendanceInfo {
  user_id: number;
  nickname: string | null;
  can_attend: boolean | null;
}

export interface ChinbaEventConfirmRequest {
  start: string; // ISO 8601, 30분 단위
  end: string;
}
