import { LuCalendar } from 'react-icons/lu';

// 동아리 상세의 탭 머리. 이 서비스에는 '일정' 하나만 있다.
export default function TeamSegmentTabs() {
  return (
    <div className="flex border-b border-gray-100">
      <div className="flex-1 py-3 text-center text-sm relative text-gray-900 font-bold">
        <span className="inline-flex items-center justify-center gap-1.5">
          <LuCalendar size={16} strokeWidth={2.5} />
          일정
        </span>
        <span className="absolute bottom-0 left-1/2 -translate-x-1/2 h-0.5 w-12 rounded-full bg-gray-900" />
      </div>
    </div>
  );
}
