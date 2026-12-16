// 원본 _lib/api/stats.ts 에서 동아리 통계만 남겼다 (사용자 수 통계는 알리미 전용)
import api from './client';

export interface TeamStats {
    total_teams: number;
    updated_at: string;
}

export const getTeamStats = async () => {
    const response = await api.get<TeamStats>('/stats/teams');
    return response.data;
};
