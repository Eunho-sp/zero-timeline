'use client';

import { useState } from 'react';

import { FiXCircle } from 'react-icons/fi';

import DateSelector from '@/(main)/chinba/create/_components/DateSelector';
import Button from '@/_components/ui/Button';
import { useCreateTeamEvent } from '@/_lib/hooks/useTeamEvents';

interface TeamEventCreateBodyProps {
  teamId: number;
  onSuccess: () => void;
}

// 동아리 '일정 잡기' 폼 본문 — 풀페이지(/chinba/team/event-create)와
// 팀 상세 임베드(?view=create) 양쪽에서 재사용한다.
export default function TeamEventCreateBody({
  teamId,
  onSuccess,
}: TeamEventCreateBodyProps) {
  const createEvent = useCreateTeamEvent(teamId);

  const [title, setTitle] = useState('');
  const [selectedDates, setSelectedDates] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const canSubmit = title.trim().length > 0 && selectedDates.length > 0 && !createEvent.isPending;

  const handleSubmit = async () => {
    if (!canSubmit) return;
    setError(null);

    try {
      await createEvent.mutateAsync({
        title: title.trim(),
        dates: selectedDates,
      });
      onSuccess();
    } catch (err: any) {
      setError(err.response?.data?.detail || '이벤트 생성에 실패했습니다');
    }
  };

  return (
    <div className="flex flex-1 min-h-0 flex-col">
      {/* Content */}
      <div className="flex-1 overflow-y-auto px-4">
        <div className="mx-auto w-full max-w-2xl">
          {error && (
            <div className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">
              {error}
            </div>
          )}

          <div className="mb-6 rounded-xl bg-gray-50 px-4 py-3">
            <p className="text-sm text-gray-500">
              전체 동아리 대상으로 생성됩니다
            </p>
          </div>

          {/* Title */}
          <div className="mb-6">
            <label className="block text-sm font-bold text-gray-700 mb-2">
              모임 이름
            </label>
            <div className="relative">
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="예: 조별과제 회의, 동아리 정기모임"
                maxLength={100}
                className="w-full rounded-xl border border-gray-200 px-4 py-3 pr-10 text-sm text-gray-800 placeholder-gray-400 outline-none focus:border-gray-900 transition-colors"
              />
              {title.length > 0 && (
                <button
                  type="button"
                  onClick={() => setTitle('')}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-300 hover:text-gray-500 transition-colors"
                >
                  <FiXCircle size={18} />
                </button>
              )}
            </div>
            <p className="mt-1 text-[11px] text-gray-400 text-right">{title.length}/100</p>
          </div>

          {/* Date selector */}
          <div className="mb-6">
            <label className="block text-sm font-bold text-gray-700 mb-2">
              날짜 선택
            </label>
            <p className="text-xs text-gray-400 mb-3">
              후보 날짜를 클릭하거나 드래그하여 선택하세요
            </p>
            <div className="rounded-xl border border-gray-200 p-4">
              <DateSelector selectedDates={selectedDates} onChange={setSelectedDates} />
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="shrink-0 px-4 py-3 pb-safe border-t border-gray-100">
        <div className="mx-auto w-full max-w-2xl">
          <Button
            variant="primary"
            size="lg"
            fullWidth
            onClick={handleSubmit}
            disabled={!canSubmit}
            className="mb-2"
          >
            {createEvent.isPending ? '만드는 중...' : '만들기'}
          </Button>
        </div>
      </div>
    </div>
  );
}
