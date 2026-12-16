'use client';

import { useToast } from '@/_context/ToastContext';

/** 구독 관리 — 아직 제공하지 않는 기능이라 버튼과 안내만 둔다. 서버 요청은 없다. */
export default function SubscriptionSection() {
  const { showToast } = useToast();

  return (
    <section className="mb-6">
      <h2 className="text-sm font-bold text-gray-800 mb-3">구독 관리</h2>
      <div className="rounded-xl border border-gray-100 bg-white p-4">
        <button
          type="button"
          onClick={() => showToast('추후 업데이트 예정입니다', 'info')}
          className="w-full rounded-xl bg-gray-900 py-3 text-sm font-semibold text-white transition-colors hover:bg-gray-800 active:scale-[0.98]"
        >
          구독하기
        </button>
      </div>
    </section>
  );
}
