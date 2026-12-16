import api from './client';
import type {
  TeamEvent,
  TeamEventCreateRequest,
  TeamEventListResponse,
  TeamEventDetail,
  TimetableEntry,
} from '@/_types/team';

export async function createTeamEvent(
  teamId: number,
  data: TeamEventCreateRequest,
): Promise<{ event_id: string; title: string; team_id: number; participant_count: number; created_at: string }> {
  const res = await api.post(`/chinba/teams/${teamId}/events`, data);
  return res.data;
}

export async function getTeamEvents(
  teamId: number,
  params?: { status?: string; skip?: number; limit?: number },
): Promise<TeamEventListResponse> {
  const res = await api.get(`/chinba/teams/${teamId}/events`, {
    params: {
      event_status: params?.status,
      skip: params?.skip,
      limit: params?.limit,
    },
  });
  return res.data;
}

export async function getTeamEventDetail(
  teamId: number,
  eventId: string,
): Promise<TeamEventDetail> {
  const res = await api.get(`/chinba/teams/${teamId}/events/${eventId}`);
  return res.data;
}

export async function getTeamTimetables(
  teamId: number,
): Promise<{ timetables: TimetableEntry[] }> {
  const res = await api.get(`/chinba/teams/${teamId}/timetables`);
  return res.data;
}
