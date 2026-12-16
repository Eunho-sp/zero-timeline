'use client';

import { useState, useEffect } from 'react';

import { useRouter, useSearchParams } from 'next/navigation';
import { FiSettings } from 'react-icons/fi';
import { LuChevronLeft } from 'react-icons/lu';

import ClubSwitcher from '@/(main)/chinba/_components/team/ClubSwitcher';
import TeamEventCreateBody from '@/(main)/chinba/_components/team/TeamEventCreateBody';
import TeamMembersModal from '@/(main)/chinba/_components/team/TeamMembersModal';
import TeamOpsPanel from '@/(main)/chinba/_components/team/TeamOpsPanel';
import ChinbaEventDetailBody from '@/(main)/chinba/event/_components/ChinbaEventDetailBody';
import TeamSegmentTabs from '@/(main)/teams/_components/TeamSegmentTabs';
import MannajaTab from '@/(main)/teams/detail/_components/MannajaTab';
import FullPageModal from '@/_components/layout/FullPageModal';
import LoadingSpinner from '@/_components/ui/LoadingSpinner';
import { useSmartBack } from '@/_lib/hooks/useSmartBack';
import { useTeamDetail } from '@/_lib/hooks/useTeam';
import { setLastTeamId } from '@/_lib/utils/chinbaSelection';
import { canEditTeam } from '@/_lib/utils/teamPermissions';
import { DESKTOP_MEDIA_QUERY, isDesktopViewport } from '@/_lib/utils/viewport';
import { useAuthInitialized } from '@/providers';

export default function TeamDetailView() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const goBack = useSmartBack('/chinba/team');

  const teamId = Number(searchParams.get('id'));

  // 데스크톱 임베드 뷰 (?view=create | ?view=event&eventId=..) — 만들기/이벤트 상세를
  // 팀 상세 프레임(세그먼트 탭 + 운영 패널) 안에서 렌더한다. 모바일은 풀페이지 라우트 유지.
  const viewParamRaw = searchParams.get('view');
  const viewEventId = searchParams.get('eventId') || '';
  const view: 'create' | 'event' | null =
    viewParamRaw === 'create' ? 'create' : viewParamRaw === 'event' && viewEventId ? 'event' : null;

  const isAuthReady = useAuthInitialized();
  const { data: team, isLoading, isError } = useTeamDetail(teamId);
  const [showMembers, setShowMembers] = useState(false);

  // 마지막으로 본 동아리를 기억 → 하단 `동아리` 탭이 여기로 바로 들어옴
  useEffect(() => {
    if (teamId) setLastTeamId(teamId);
  }, [teamId]);

  // 임베드 뷰는 데스크톱 전용 — 모바일 뷰포트(딥링크·리사이즈)면 동등한 풀페이지 라우트로 치환
  useEffect(() => {
    if (!view || !teamId) return;
    const toFullPage = () => {
      if (view === 'create') {
        const params = new URLSearchParams({ id: String(teamId) });
        router.replace(`/chinba/team/event-create?${params.toString()}`);
      } else {
        const returnTo = encodeURIComponent(`/chinba/team/detail?id=${teamId}&tab=mannaja`);
        router.replace(`/chinba/event?id=${viewEventId}&returnTo=${returnTo}`);
      }
    };
    if (!isDesktopViewport()) {
      toFullPage();
      return;
    }
    const mql = window.matchMedia(DESKTOP_MEDIA_QUERY);
    const onChange = (e: MediaQueryListEvent) => {
      if (!e.matches) toFullPage();
    };
    mql.addEventListener('change', onChange);
    return () => mql.removeEventListener('change', onChange);
  }, [view, teamId, viewEventId, router]);

  // 임베드 뷰는 FullPageModal 없이 렌더되므로 ESC = 목록 복귀를 직접 처리
  useEffect(() => {
    if (!view) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        router.replace(`/chinba/team/detail?id=${teamId}&tab=mannaja`);
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [view, teamId, router]);

  const handleSettingsClick = () => {
    router.push(`/chinba/team/settings?id=${teamId}`);
  };

  // 만들기/이벤트 상세 진입 — 데스크톱은 임베드(?view=), 모바일은 기존 풀페이지 라우트
  const goCreate = () => {
    const params = new URLSearchParams({ id: String(teamId) });
    if (isDesktopViewport()) {
      params.set('tab', 'mannaja');
      params.set('view', 'create');
      router.push(`/chinba/team/detail?${params.toString()}`);
    } else {
      router.push(`/chinba/team/event-create?${params.toString()}`);
    }
  };

  const goEvent = (eventId: string) => {
    if (isDesktopViewport()) {
      router.push(`/chinba/team/detail?id=${teamId}&tab=mannaja&view=event&eventId=${eventId}`);
    } else {
      const returnTo = encodeURIComponent(`/chinba/team/detail?id=${teamId}&tab=mannaja`);
      router.push(`/chinba/event?id=${eventId}&returnTo=${returnTo}`);
    }
  };

  const closeView = () => {
    router.replace(`/chinba/team/detail?id=${teamId}&tab=mannaja`);
  };

  if (!teamId) {
    return (
      <div className="flex h-full flex-col items-center justify-center bg-white">
        <p className="text-sm text-gray-400 mb-3">잘못된 접근입니다</p>
        <button
          onClick={goBack}
          className="rounded-lg bg-gray-100 px-4 py-2 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-200"
        >
          돌아가기
        </button>
      </div>
    );
  }

  if (!isAuthReady || isLoading) {
    return (
      <div className="flex h-full items-center justify-center bg-white">
        <LoadingSpinner />
      </div>
    );
  }

  if (isError || !team) {
    return (
      <div className="flex h-full flex-col items-center justify-center bg-white">
        <p className="text-sm text-gray-400 mb-3">동아리 정보를 불러오지 못했습니다</p>
        <button
          onClick={goBack}
          className="rounded-lg bg-gray-100 px-4 py-2 text-sm font-medium text-gray-600 transition-colors hover:bg-gray-200"
        >
          돌아가기
        </button>
      </div>
    );
  }

  const settingsButton = (
    <button
      onClick={handleSettingsClick}
      className="rounded-full p-2 text-gray-600 transition-all hover:bg-gray-100 hover:text-gray-900 active:scale-95"
      aria-label="설정"
    >
      <FiSettings size={20} />
    </button>
  );

  const canOps = canEditTeam(team.my_role);

  const opsPanel = canOps ? (
    <TeamOpsPanel
      teamId={teamId}
      inviteCode={team.invite_code}
      onOpenMembers={() => setShowMembers(true)}
      onCreateEvent={goCreate}
    />
  ) : null;

  const teamModals = (
    <>
      {/* Operations modals (desktop panel actions) */}
      {canOps && (
        <>
          <TeamMembersModal
            isOpen={showMembers}
            onClose={() => setShowMembers(false)}
            teamId={teamId}
            myRole={team.my_role}
          />
        </>
      )}
    </>
  );

  // 데스크톱 임베드 뷰 — 동아리 헤더·세그먼트 탭 없이 콘텐츠를 화면 최상단까지 올려
  // 양쪽 사이드바(앱 사이드바 + 운영 패널)만 남긴다. 8~24시 시간 그리드의 스크롤을 줄이기 위함.
  if (view) {
    return (
      <div className="flex-1 h-full min-h-0 flex flex-col animate-fadeIn bg-white">
        <div className="flex min-h-0 flex-1 flex-row">
          {/* Main column */}
          <div className="flex min-w-0 flex-1 flex-col">
            <div className="shrink-0 flex items-center gap-1.5 px-3 pt-3 pb-1">
              <button
                onClick={closeView}
                className="group rounded-full p-1.5 text-gray-600 transition-all hover:bg-gray-100 hover:text-gray-900 active:scale-95"
                aria-label="목록으로"
              >
                <LuChevronLeft size={22} strokeWidth={2.5} className="transition-transform group-hover:-translate-x-0.5" />
              </button>
              <span className="text-base font-bold text-gray-800">
                {view === 'create' ? '일정 잡기' : team.name}
              </span>
            </div>
            <div className="flex min-h-0 flex-1 flex-col pt-2">
              {view === 'create' ? (
                <TeamEventCreateBody
                  teamId={teamId}
                  onSuccess={closeView}
                />
              ) : (
                <ChinbaEventDetailBody
                  key={viewEventId}
                  eventId={viewEventId}
                  variant="embedded"
                  onDeleted={closeView}
                />
              )}
            </div>
          </div>

          {/* Desktop-only operations panel (운영진 only) */}
          {opsPanel}
        </div>
        {teamModals}
      </div>
    );
  }

  return (
    // 동아리 메인은 하단 탭바(홈·동아리·MY)가 떠 있는 경로라 뒤로가기가 없어도 나갈 수 있다
    // (chinba/layout.tsx의 BOTTOM_TAB_PATHS). 일정 상세·일정 잡기는 탭바가 없으므로 그대로 둔다.
    <FullPageModal
      isOpen={true}
      onClose={goBack}
      showBackButton={false}
      title={<ClubSwitcher currentTeamId={teamId} currentName={team.name} />}
      headerRight={settingsButton}
    >
      <div className="flex min-h-0 flex-1 flex-row">
        {/* Main column */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Segment Tabs */}
          <div className="shrink-0">
            <TeamSegmentTabs />
          </div>

          {/* Tab Content */}
          <div className="flex-1 min-h-0 overflow-y-auto px-4 py-6">
            <MannajaTab
              teamId={teamId}
              myRole={team.my_role}
              memberCount={team.member_count}
              inviteCode={team.invite_code}
              terminology="club"
              onCreateEvent={goCreate}
              onOpenEvent={goEvent}
            />
          </div>
        </div>

        {/* Desktop-only operations panel (운영진 only) */}
        {opsPanel}
      </div>
      {teamModals}
    </FullPageModal>
  );
}
