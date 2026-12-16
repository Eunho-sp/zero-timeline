'use client';

// 일정 확정 패널 (신규) — 만든 사람·동아리 운영진에게만 보인다.
// 추천 시간을 누르면 값이 채워지고, 날짜·시간을 직접 고를 수도 있다.
import { useMemo, useState } from 'react';

import Button from '@/_components/ui/Button';
import ConfirmModal from '@/_components/ui/ConfirmModal';
import { getErrorMessage } from '@/_lib/api/client';
import { useConfirmChinbaEvent } from '@/_lib/hooks/useChinba';
import type { ChinbaEventDetail, ChinbaRecommendedTime } from '@/_types/chinba';

const DAYS = ['일', '월', '화', '수', '목', '금', '토'];

function dateLabel(date: string): string {
  const d = new Date(`${date}T00:00:00`);
  return `${d.getMonth() + 1}/${d.getDate()}(${DAYS[d.getDay()]})`;
}

/** 분 → "HH:MM" */
const toHHMM = (min: number) => `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
const toMin = (hhmm: string) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5));

/** 날짜 + 분 → 서버가 받는 ISO 문자열. 24:00 은 다음 날 00:00 으로 보낸다. */
function toIso(date: string, min: number): string {
  if (min < 24 * 60) return `${date}T${toHHMM(min)}:00`;
  const next = new Date(`${date}T00:00:00`);
  next.setDate(next.getDate() + 1);
  const ymd = `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, '0')}-${String(next.getDate()).padStart(2, '0')}`;
  return `${ymd}T00:00:00`;
}

interface ConfirmEventPanelProps {
  event: ChinbaEventDetail;
  onNotify: (message: string, type?: 'success' | 'error' | 'info') => void;
}

export default function ConfirmEventPanel({ event, onNotify }: ConfirmEventPanelProps) {
  const confirmMutation = useConfirmChinbaEvent(event.event_id);
  const submittedCount = event.participants.filter((p) => p.has_submitted).length;

  const first = event.recommended_times[0];
  const [date, setDate] = useState(first?.date ?? event.dates[0]);
  const [startMin, setStartMin] = useState(first ? toMin(first.start_time) : event.start_hour * 60);
  const [endMin, setEndMin] = useState(first ? toMin(first.end_time) || 24 * 60 : event.start_hour * 60 + 60);
  const [asking, setAsking] = useState(false);

  const startOptions = useMemo(() => {
    const out: number[] = [];
    for (let m = event.start_hour * 60; m < event.end_hour * 60; m += 30) out.push(m);
    return out;
  }, [event.start_hour, event.end_hour]);
  const endOptions = useMemo(() => startOptions.map((m) => m + 30).filter((m) => m > startMin), [startOptions, startMin]);

  const applyRecommendation = (rec: ChinbaRecommendedTime) => {
    setDate(rec.date);
    setStartMin(toMin(rec.start_time));
    setEndMin(toMin(rec.end_time) || 24 * 60);
  };

  const handleStartChange = (value: number) => {
    setStartMin(value);
    if (endMin <= value) setEndMin(value + 30);
  };

  const handleConfirm = async () => {
    setAsking(false);
    try {
      await confirmMutation.mutateAsync({ start: toIso(date, startMin), end: toIso(date, endMin) });
      onNotify('일정이 확정되었습니다', 'success');
    } catch (err) {
      onNotify(getErrorMessage(err, '확정하지 못했습니다'), 'error');
    }
  };

  const selectClass = 'rounded-lg border border-gray-200 bg-white px-2 py-2 text-sm outline-none focus:border-gray-900';
  const summary = `${dateLabel(date)} ${toHHMM(startMin)}~${toHHMM(endMin)}`;

  return (
    <div className="mb-4 rounded-xl border border-gray-900 p-3">
      <h3 className="text-sm font-bold text-gray-900">일정 확정하기</h3>
      <p className="mt-0.5 text-xs text-gray-500">
        확정하면 참여자가 더 이상 시간을 수정할 수 없고, 지금 입력된 내용으로 참석 가능 여부가 기록됩니다.
      </p>

      {event.recommended_times.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {event.recommended_times.slice(0, 3).map((rec, i) => (
            <button key={i} type="button" onClick={() => applyRecommendation(rec)}
              className="rounded-full bg-gray-100 px-2.5 py-1 text-xs text-gray-700 hover:bg-gray-200">
              {dateLabel(rec.date)} {rec.start_time}~{rec.end_time} · {rec.available_count}명 가능
            </button>
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <select aria-label="확정 날짜" className={selectClass} value={date} onChange={(e) => setDate(e.target.value)}>
          {event.dates.map((d) => <option key={d} value={d}>{dateLabel(d)}</option>)}
        </select>
        <select aria-label="시작 시간" className={selectClass} value={startMin} onChange={(e) => handleStartChange(Number(e.target.value))}>
          {startOptions.map((m) => <option key={m} value={m}>{toHHMM(m)}</option>)}
        </select>
        <span className="text-sm text-gray-400">~</span>
        <select aria-label="끝 시간" className={selectClass} value={endMin} onChange={(e) => setEndMin(Number(e.target.value))}>
          {endOptions.map((m) => <option key={m} value={m}>{toHHMM(m)}</option>)}
        </select>
      </div>

      {submittedCount === 0 && (
        <p className="mt-2 text-xs text-amber-700">아직 시간을 제출한 참여자가 없습니다. 한 명 이상 제출해야 확정할 수 있습니다.</p>
      )}

      <Button variant="primary" size="sm" fullWidth className="mt-3"
        disabled={confirmMutation.isPending || submittedCount === 0} onClick={() => setAsking(true)}>
        {confirmMutation.isPending ? '확정하는 중...' : `${summary} 로 확정`}
      </Button>

      <ConfirmModal isOpen={asking} confirmLabel="확정" cancelLabel="닫기" onConfirm={handleConfirm} onCancel={() => setAsking(false)}>
        {summary} 로 확정하시겠습니까?
        <br />
        <span className="text-xs text-gray-400">확정 후에는 시간을 바꿀 수 없습니다. 일정 자체를 취소할 수는 있습니다</span>
      </ConfirmModal>
    </div>
  );
}
