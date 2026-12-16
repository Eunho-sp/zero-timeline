'use client';

import { useRouter, usePathname } from 'next/navigation';

import { useCallback } from 'react';

import { FiPlus, FiCalendar, FiUsers } from 'react-icons/fi';

import LoadingSpinner from '@/_components/ui/LoadingSpinner';
import { useTeamEvents } from '@/_lib/hooks/useTeamEvents';
import { formatDateRanges } from '@/_lib/utils/dateRange';
import { canEditTeam } from '@/_lib/utils/teamPermissions';
import type { TeamRole, TeamEvent } from '@/_types/team';

import TeamSetupGuide from './TeamSetupGuide';
interface MannajaTabProps {
  teamId: number;
  myRole: TeamRole;
  memberCount: number;
  inviteCode: string | null;
  terminology?: 'team' | 'club';
  // 호스트(TeamDetailView)가 임베드 뷰로 열고 싶을 때 제공 — 미제공 시 기존 라우트 이동
  onCreateEvent?: () => void;
  onOpenEvent?: (eventId: string) => void;
}

export default function MannajaTab({
  teamId,
  myRole,
  memberCount,
  inviteCode,
  terminology = 'team',
  onCreateEvent,
  onOpenEvent,
}: MannajaTabProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { data, isLoading } = useTeamEvents(teamId);

  // 이벤트 상세로 이동하면서, 돌아올 경로를 넘긴다.
  // 현재 위치(pathname)를 그대로 쓰므로 /teams/detail·/chinba/team/detail 어디서든 동작.
  const openEvent = useCallback(
    (eventId: string) => {
      if (onOpenEvent) {
        onOpenEvent(eventId);
        return;
      }
      const returnTo = encodeURIComponent(`${pathname}?id=${teamId}&tab=mannaja`);
      router.push(`/chinba/event?id=${eventId}&returnTo=${returnTo}`);
    },
    [onOpenEvent, router, pathname, teamId],
  );

  const canCreate = canEditTeam(myRole);
  const events = data?.events ?? [];

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <LoadingSpinner />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 팀 셋업 가이드 (captain/executive만) */}
      {canCreate && memberCount <= 1 && (
        <TeamSetupGuide inviteCode={inviteCode} terminology={terminology} />
      )}

      {/* Create button for captain/executive */}
      {canCreate && (
        <button
          onClick={() => {
            if (onCreateEvent) {
              onCreateEvent();
              return;
            }
            const params = new URLSearchParams({ id: String(teamId) });
            router.push(`/chinba/team/event-create?${params.toString()}`);
          }}
          className="flex w-full items-center justify-center gap-2 rounded-xl border-2 border-dashed border-gray-200 py-4 text-sm font-medium text-gray-400 transition-colors hover:border-gray-300 hover:text-gray-500 active:scale-[0.98]"
        >
          <FiPlus size={18} />
          <span>일정 잡기</span>
        </button>
      )}

      {events.length === 0 ? (
        /* 기존 빈 상태 유지 */
        <div className="flex flex-col items-center justify-center py-16">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-gray-50">
            <FiCalendar size={24} className="text-gray-300" />
          </div>
          <p className="text-sm font-medium text-gray-500 mb-1">아직 일정이 없습니다</p>
          <p className="text-xs text-gray-400 text-center">
            {canCreate
              ? '위의 버튼을 눌러 일정 조율을 시작하세요'
              : terminology === 'club'
                ? '회장 또는 운영진이 일정 조율을 생성할 수 있습니다'
                : '팀장 또는 임원이 일정 조율을 생성할 수 있습니다'}
          </p>
        </div>
      ) : (
        events.map((event) => (
          <EventCard
            key={event.event_id}
            event={event}
            onClick={() => openEvent(event.event_id)}
          />
        ))
      )}
    </div>
  );
}

function EventCard({ event, onClick }: { event: TeamEvent; onClick: () => void }) {
  const progressPercent =
    event.total_participants > 0
      ? Math.round((event.submitted_count / event.total_participants) * 100)
      : 0;

  return (
    <div
      onClick={onClick}
      className="cursor-pointer rounded-xl border border-gray-100 bg-white p-4 shadow-sm transition-shadow hover:shadow-md active:scale-[0.98]"
    >
      <div className="flex items-start justify-between mb-2">
        <h3 className="text-sm font-bold text-gray-800 truncate flex-1">{event.title}</h3>
        <span
          className={`ml-2 shrink-0 rounded-full px-2 py-0.5 text-[10px] font-medium ${
            event.status === 'active'
              ? 'bg-green-50 text-green-600'
              : event.status === 'confirmed'
                ? 'bg-emerald-50 text-emerald-700'
              : event.status === 'completed'
                ? 'bg-blue-50 text-blue-600'
                : 'bg-gray-50 text-gray-400'
          }`}
        >
          {/* [zero-timeline] 확정·취소 상태 추가 */}
          {event.status === 'active'
            ? '진행 중'
            : event.status === 'confirmed'
              ? '확정'
              : event.status === 'completed'
                ? '완료됨'
                : event.status === 'cancelled'
                  ? '취소됨'
                  : '지난 일정'}
        </span>
      </div>

      {/* Dates */}
      <div className="flex items-center gap-1.5 mb-2">
        <FiCalendar size={12} className="text-gray-400" />
        <p className="text-xs text-gray-500 truncate">
          {formatDateRanges(event.dates)}
        </p>
      </div>

      <div className="flex flex-wrap gap-1 mb-2">
        <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-medium text-blue-600">
          전체
        </span>
      </div>

      {/* Participant progress */}
      <div className="flex items-center gap-2">
        <FiUsers size={12} className="text-gray-400" />
        <div className="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
          <div
            className="h-full rounded-full bg-gray-800 transition-all"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
        <span className="text-[10px] font-medium text-gray-500">
          {event.submitted_count}/{event.total_participants}
        </span>
      </div>
    </div>
  );
}
