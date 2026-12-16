'use client';

import { useState, useCallback, useEffect, useRef } from 'react';

import { useSearchParams, useRouter } from 'next/navigation';
import { FiEdit2, FiShare2, FiTrash2, FiCheckCircle, FiLink, FiXCircle } from 'react-icons/fi';

import ConfirmModal from '@/_components/ui/ConfirmModal';
import LoadingSpinner from '@/_components/ui/LoadingSpinner';
import StatusBadge, { formatConfirmed } from '@/_components/ui/StatusBadge';
import Toast from '@/_components/ui/Toast';
import { getErrorMessage } from '@/_lib/api/client';
import {
  useCancelChinbaEvent,
  useChinbaEventDetail,
  useCompleteChinbaEvent,
  useDeleteChinbaEvent,
  useJoinChinbaEvent,
} from '@/_lib/hooks/useChinba';
import { useUser } from '@/_lib/hooks/useUser';
import { formatDateRanges } from '@/_lib/utils/dateRange';

import EditTitleModal from './EditTitleModal';
import MyScheduleTab from './MyScheduleTab';
import TeamJoinGate from './TeamJoinGate';
import TeamScheduleTab from './TeamScheduleTab';

interface ChinbaEventDetailBodyProps {
  eventId: string;
  // page: 풀페이지 라우트(/chinba/event) — 서브탭을 URL(tab=team|my)과 동기화.
  // embedded: 팀 상세 임베드 — 팀 상세의 tab 파라미터와 충돌하므로 URL 동기화 없이 로컬 state만 사용.
  variant: 'page' | 'embedded';
  onDeleted: () => void;
}

function readLastTab(lastTabKey: string): 'team' | 'my' | null {
  try {
    const stored = localStorage.getItem(lastTabKey);
    if (stored === 'my' || stored === 'team') return stored;
  } catch {
    // ignore localStorage errors
  }
  return null;
}

// 친바 이벤트 상세 본문 — 풀페이지(ChinbaDetailClient)와 팀 상세 임베드 양쪽에서 재사용한다.
export default function ChinbaEventDetailBody({
  eventId,
  variant,
  onDeleted,
}: ChinbaEventDetailBodyProps) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const lastTabKey = `chinba:event:${eventId}:last-tab`;
  const isPage = variant === 'page';

  const { user, isLoggedIn, isAuthLoaded } = useUser();
  const { data: event, isLoading, error } = useChinbaEventDetail(eventId);
  const deleteMutation = useDeleteChinbaEvent();
  const completeMutation = useCompleteChinbaEvent();
  // [zero-timeline] 참여(조회와 분리)·취소
  const cancelMutation = useCancelChinbaEvent(eventId);
  const joinMutation = useJoinChinbaEvent(eventId);

  const TAB_INDEX: Record<'team' | 'my', number> = { team: 0, my: 1 };
  const [activeTab, setActiveTab] = useState<'team' | 'my'>(() => {
    if (isPage) return searchParams.get('tab') === 'my' ? 'my' : 'team';
    return readLastTab(lastTabKey) ?? 'team';
  });
  const [slideDirection, setSlideDirection] = useState<'left' | 'right'>('right');
  const [isAnimating, setIsAnimating] = useState(false);
  const pendingTabRef = useRef<'team' | 'my' | null>(null);

  // URL → 탭 동기화 (브라우저 뒤로/앞으로) — 풀페이지 전용
  useEffect(() => {
    if (!isPage) return;
    const tab = searchParams.get('tab');
    if (tab === 'my' || tab === 'team') {
      if (pendingTabRef.current) {
        if (pendingTabRef.current === tab) {
          pendingTabRef.current = null;
        }
        return;
      }
      if (tab === activeTab) return;
      const direction = TAB_INDEX[tab] > TAB_INDEX[activeTab] ? 'right' : 'left';
      setSlideDirection(direction);
      setIsAnimating(true);
      setActiveTab(tab);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isPage, searchParams, activeTab]);

  // 마지막 탭 복원 (tab 파라미터 없이 진입 시) — 풀페이지 전용
  useEffect(() => {
    if (!isPage) return;
    const tab = searchParams.get('tab');
    if (tab === 'my' || tab === 'team') return;
    const stored = readLastTab(lastTabKey);
    if (stored) {
      pendingTabRef.current = stored;
      setActiveTab(stored);
      const params = new URLSearchParams(searchParams.toString());
      params.set('tab', stored);
      router.replace(`/chinba/event?${params.toString()}`);
    }
  }, [isPage, lastTabKey, router, searchParams]);

  const handleTabChange = (tab: 'team' | 'my') => {
    if (tab === activeTab) return;
    const direction = TAB_INDEX[tab] > TAB_INDEX[activeTab] ? 'right' : 'left';
    setSlideDirection(direction);
    setIsAnimating(true);
    setActiveTab(tab);
    try {
      localStorage.setItem(lastTabKey, tab);
    } catch {
      // ignore localStorage errors
    }
    if (!isPage) return;
    pendingTabRef.current = tab;
    const params = new URLSearchParams(searchParams.toString());
    params.set('tab', tab);
    router.replace(`/chinba/event?${params.toString()}`);
  };

  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [showCompleteModal, setShowCompleteModal] = useState(false);
  const [showCancelModal, setShowCancelModal] = useState(false);
  const [showEditTitle, setShowEditTitle] = useState(false);
  const [toastMessage, setToastMessage] = useState('');
  const [toastVisible, setToastVisible] = useState(false);
  const [toastType, setToastType] = useState<'success' | 'error' | 'info'>('info');
  const [toastKey, setToastKey] = useState(0);

  const showToast = useCallback((message: string, type: 'success' | 'error' | 'info' = 'info') => {
    setToastMessage(message);
    setToastType(type);
    setToastVisible(true);
    setToastKey(prev => prev + 1);
  }, []);

  // 내 일정 저장 직후 리다이렉트로 넘어온 토스트 소비 — 풀페이지 전용
  useEffect(() => {
    if (!isPage) return;
    const toastParam = searchParams.get('toast');
    if (toastParam !== 'save') return;
    showToast('저장되었습니다');
    const params = new URLSearchParams(searchParams.toString());
    params.delete('toast');
    router.replace(`/chinba/event?${params.toString()}`);
  }, [isPage, router, searchParams, showToast]);

  const isCreator = isLoggedIn && user && event && user.id === event.creator_id;
  const isActive = event?.status === 'active';
  const isCompleted = event?.status === 'completed';
  const isExpired = event?.status === 'expired';
  // [zero-timeline] 확정 흐름: 확정·완료·취소는 서버가 내려준 can_manage(만든 사람 또는 운영진)를 따른다.
  // 버튼을 숨기는 것은 안내일 뿐이고, 허용 여부는 서버가 다시 검사한다.
  const isConfirmed = event?.status === 'confirmed';
  const isCancelled = event?.status === 'cancelled';
  const canManage = !!event?.can_manage;

  // 공유 링크는 항상 정규 풀페이지 URL로 — 임베드 URL(팀 상세 ?view=event)이 공유되지 않도록
  const getShareUrl = useCallback(
    () => `${window.location.origin}/chinba/event?id=${encodeURIComponent(eventId)}&tab=team`,
    [eventId],
  );

  const handleShare = useCallback(async () => {
    const url = getShareUrl();
    const text = `${event?.title || '일정 조율'}에 참여하세요!`;

    if (navigator.share) {
      try {
        await navigator.share({ title: event?.title, text, url });
      } catch {
        // cancelled
      }
    } else {
      await navigator.clipboard.writeText(url);
      showToast('링크가 복사되었습니다');
    }
  }, [event?.title, getShareUrl, showToast]);

  const handleCopyLink = useCallback(async () => {
    await navigator.clipboard.writeText(getShareUrl());
    showToast('링크가 복사되었습니다');
  }, [getShareUrl, showToast]);

  const handleDelete = async () => {
    try {
      await deleteMutation.mutateAsync(eventId);
      onDeleted();
    } catch (err) {
      // 서버가 거절한 이유(다른 참여자의 입력이 있어 삭제 대신 취소 등)를 그대로 보여준다
      showToast(getErrorMessage(err, '삭제에 실패했습니다'), 'error');
    }
    setShowDeleteModal(false);
  };

  const handleComplete = async () => {
    try {
      await completeMutation.mutateAsync(eventId);
      showToast('완료 처리되었습니다', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, '완료 처리에 실패했습니다'), 'error');
    }
    setShowCompleteModal(false);
  };

  const handleCancel = async () => {
    setShowCancelModal(false);
    try {
      await cancelMutation.mutateAsync();
      showToast('일정이 취소되었습니다', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, '취소에 실패했습니다'), 'error');
    }
  };

  const handleJoin = async () => {
    try {
      const result = await joinMutation.mutateAsync();
      showToast(result.message, 'success');
    } catch (err) {
      showToast(getErrorMessage(err, '참여하지 못했습니다'), 'error');
    }
  };

  // Loading state
  if (!isAuthLoaded || isLoading) {
    return (
      <div className="flex h-full items-center justify-center">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  // 동아리 일정인데 아직 멤버가 아님 — 공유 링크만 받고 들어온 경우.
  // 여기서 끝내므로 헤더의 공유·삭제 버튼과 탭이 아예 렌더되지 않는다.
  if (event && event.team_id && !event.is_team_member) {
    return <TeamJoinGate eventId={eventId} event={event} />;
  }

  // Error state
  if (error || !event) {
    return (
      <div className="flex h-full flex-col items-center justify-center">
        <p className="text-sm text-gray-500">이벤트를 찾을 수 없습니다</p>
        <button
          onClick={() => router.push('/')}
          className="mt-4 text-sm text-blue-600 hover:underline"
        >
          홈으로 돌아가기
        </button>
      </div>
    );
  }

  return (
    <>
      {/* Event Detail Header */}
      <div className="shrink-0 px-4 pb-2 border-b border-gray-100">
        <div className="flex items-center justify-between">
          {variant === 'embedded' ? (
            // 임베드에서는 FullPageModal 헤더가 없으므로 제목을 여기서 보여준다
            <div className="min-w-0">
              <h2 className="truncate text-sm font-bold text-gray-800">{event.title || '친바'}</h2>
              <p className="text-[11px] text-gray-500 truncate">{formatDateRanges(event.dates)}</p>
            </div>
          ) : (
            <div className="flex min-w-0 items-center gap-2">
              <StatusBadge status={event.status} />
              <p className="text-[11px] text-gray-500 truncate">{formatDateRanges(event.dates)}</p>
            </div>
          )}

          <div className="flex items-center gap-1 shrink-0">
            {/* [zero-timeline] 제목 수정 — 만든 사람, 모집중일 때만 (서버도 같은 규칙을 검사한다) */}
            {isCreator && isActive && (
              <button
                onClick={() => setShowEditTitle(true)}
                className="rounded-full p-2 text-gray-600 hover:bg-gray-100 transition-colors"
                title="제목 수정"
                aria-label="제목 수정"
              >
                <FiEdit2 size={16} />
              </button>
            )}
            {canManage && isConfirmed && (
              <button
                onClick={() => setShowCompleteModal(true)}
                className="rounded-full p-2 text-emerald-600 hover:bg-emerald-50 transition-colors"
                title="완료 처리"
              >
                <FiCheckCircle size={18} />
              </button>
            )}
            {canManage && (isActive || isConfirmed) && (
              <button
                onClick={() => setShowCancelModal(true)}
                className="rounded-full p-2 text-amber-600 hover:bg-amber-50 transition-colors"
                title="일정 취소"
              >
                <FiXCircle size={18} />
              </button>
            )}
            <button
              onClick={handleCopyLink}
              className="rounded-full p-2 text-gray-600 hover:bg-gray-100 transition-colors"
              title="링크 복사"
            >
              <FiLink size={17} />
            </button>
            <button
              onClick={handleShare}
              className="rounded-full p-2 text-gray-600 hover:bg-gray-100 transition-colors"
              title="공유"
            >
              <FiShare2 size={18} />
            </button>
            {isCreator && (
              <button
                onClick={() => setShowDeleteModal(true)}
                className="rounded-full p-2 text-red-500 hover:bg-red-50 transition-colors"
              >
                <FiTrash2 size={16} />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Status Banner */}
      {isCompleted && (
        <div className="px-4 py-2 bg-emerald-50 border-b border-emerald-100">
          <p className="text-xs text-emerald-700 text-center font-medium">완료된 일정입니다</p>
        </div>
      )}
      {isExpired && (
        <div className="px-4 py-2 bg-gray-50 border-b border-gray-100">
          <p className="text-xs text-gray-500 text-center font-medium">
            후보 날짜가 모두 지나 만료된 일정입니다. 더 이상 변경할 수 없습니다
          </p>
        </div>
      )}
      {/* [zero-timeline] 확정·취소 안내, 참여 버튼 */}
      {isConfirmed && (
        <div className="px-4 py-3 bg-emerald-50 border-b border-emerald-100">
          <p className="text-sm font-bold text-emerald-800">
            {formatConfirmed(event.confirmed_start, event.confirmed_end)} 로 확정되었습니다
          </p>
          <p className="mt-0.5 text-xs text-emerald-700">
            참석 가능 {event.attendances.filter((a) => a.can_attend === true).length}명 / 전체 {event.attendances.length}명
            {' '}· 확정 후에는 시간을 수정할 수 없습니다
          </p>
        </div>
      )}
      {isCancelled && (
        <div className="px-4 py-2 bg-red-50 border-b border-red-100">
          <p className="text-xs text-red-600 text-center font-medium">취소된 일정입니다. 더 이상 변경할 수 없습니다</p>
        </div>
      )}
      {isActive && !event.is_participant && (
        <div className="flex items-center justify-between gap-3 px-4 py-2.5 bg-blue-50 border-b border-blue-100">
          <p className="text-xs text-blue-800">아직 참여하지 않은 일정입니다</p>
          <button
            onClick={handleJoin}
            disabled={joinMutation.isPending}
            className="shrink-0 rounded-full bg-blue-600 px-3 py-1.5 text-xs font-bold text-white disabled:bg-blue-300"
          >
            {joinMutation.isPending ? '참여 중...' : '참여하기'}
          </button>
        </div>
      )}

      {/* Tabs (only show if active) */}
      {isActive && (
        <div className="shrink-0 flex border-b border-gray-200">
          <button
            onClick={() => handleTabChange('team')}
            className={`flex-1 py-2.5 text-sm font-medium transition-colors ${activeTab === 'team'
              ? 'text-gray-900 border-b-2 border-gray-900'
              : 'text-gray-400'
              }`}
          >
            전체 일정
          </button>
          <button
            onClick={() => handleTabChange('my')}
            className={`flex-1 py-2.5 text-sm font-medium transition-colors ${activeTab === 'my'
              ? 'text-gray-900 border-b-2 border-gray-900'
              : 'text-gray-400'
              }`}
          >
            내 일정
          </button>
        </div>
      )}

      {/* Tab Content */}
      <div className="flex-1 overflow-y-auto pt-4">
        <div className="overflow-clip">
          <div
            key={activeTab}
            className={
              isAnimating
                ? slideDirection === 'right'
                  ? 'animate-slideInRight'
                  : 'animate-slideInLeft'
                : ''
            }
            onAnimationEnd={() => setIsAnimating(false)}
          >
            {(!isActive || activeTab === 'team') && (
              <TeamScheduleTab event={event} onNotify={showToast} />
            )}
            {isActive && activeTab === 'my' && (
              <MyScheduleTab
                eventId={eventId}
                dates={event.dates}
                startHour={event.start_hour}
                endHour={event.end_hour}
                isLoggedIn={isLoggedIn}
                onAfterSave={
                  isPage
                    ? undefined
                    : () => {
                        handleTabChange('team');
                        showToast('저장되었습니다');
                      }
                }
              />
            )}
          </div>
        </div>
      </div>

      {/* Copy/save toast */}
      <Toast
        message={toastMessage}
        isVisible={toastVisible}
        onClose={() => setToastVisible(false)}
        type={toastType}
        duration={2000}
        triggerKey={toastKey}
      />

      {showEditTitle && (
        <EditTitleModal
          eventId={eventId}
          currentTitle={event.title}
          onClose={() => setShowEditTitle(false)}
          onNotify={showToast}
        />
      )}

      {/* Delete Modal */}
      <ConfirmModal
        isOpen={showDeleteModal}
        variant="danger"
        confirmLabel="삭제"
        onConfirm={handleDelete}
        onCancel={() => setShowDeleteModal(false)}
      >
        이 일정을 삭제하시겠습니까?
        <br />
        <span className="text-xs text-gray-400">
          다른 참여자가 시간을 입력한 일정은 삭제할 수 없고 취소만 할 수 있습니다
        </span>
      </ConfirmModal>

      {/* [zero-timeline] Cancel Modal */}
      <ConfirmModal
        isOpen={showCancelModal}
        variant="danger"
        confirmLabel="일정 취소"
        cancelLabel="닫기"
        onConfirm={handleCancel}
        onCancel={() => setShowCancelModal(false)}
      >
        이 일정을 취소하시겠습니까?
        <br />
        <span className="text-xs text-gray-400">취소한 일정은 다시 열 수 없습니다. 입력된 시간은 기록으로 남습니다</span>
      </ConfirmModal>

      {/* Complete Modal */}
      <ConfirmModal
        isOpen={showCompleteModal}
        confirmLabel="완료"
        onConfirm={handleComplete}
        onCancel={() => setShowCompleteModal(false)}
      >
        이 일정을 완료 처리하시겠습니까?
        <br />
        <span className="text-xs text-gray-400">완료 후에는 일정 수정이 불가합니다</span>
      </ConfirmModal>
    </>
  );
}
