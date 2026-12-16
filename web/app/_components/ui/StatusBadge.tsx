// 일정 상태 배지 (신규)
import { CHINBA_STATUS_LABEL, type ChinbaEventStatus } from '@/_types/chinba';

const STYLE: Record<ChinbaEventStatus, string> = {
  active: 'bg-blue-50 text-blue-700',
  confirmed: 'bg-emerald-50 text-emerald-700',
  completed: 'bg-gray-100 text-gray-600',
  cancelled: 'bg-red-50 text-red-600',
  expired: 'bg-amber-50 text-amber-700',
};

export default function StatusBadge({ status }: { status: ChinbaEventStatus }) {
  return (
    <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold ${STYLE[status]}`}>
      {CHINBA_STATUS_LABEL[status]}
    </span>
  );
}

const DAYS = ['일', '월', '화', '수', '목', '금', '토'];

/** "12/17(목) 15:00~17:00" — 확정 시간 표시용 */
export function formatConfirmed(start: string | null, end: string | null): string {
  if (!start || !end) return '';
  const s = new Date(start);
  const hhmm = (v: string) => v.slice(11, 16);
  const endLabel = hhmm(end) === '00:00' ? '24:00' : hhmm(end);
  return `${s.getMonth() + 1}/${s.getDate()}(${DAYS[s.getDay()]}) ${hhmm(start)}~${endLabel}`;
}
