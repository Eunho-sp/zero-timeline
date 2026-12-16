'use client';

// 앱 공용 Provider (신규). 원본 providers.tsx(1463행)는 푸시·네이티브·온보딩까지 다뤄 가져오지 않았다.
import { useEffect, useState, type ReactNode } from 'react';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { usePathname } from 'next/navigation';

import { ToastProvider } from '@/_context/ToastContext';

// 원본 화면(TeamDetailView 등)이 '@/providers' 에서 가져오는 이름을 그대로 내보낸다
export { useAuthInitialized } from '@/_lib/hooks/useUser';

/** 앱 안에서 한 번이라도 이동했는지 기록한다 — useSmartBack 이 뒤로가기/홈 이동을 고를 때 쓴다. */
function HistoryMarker() {
  const pathname = usePathname();
  useEffect(() => {
    const key = '__zt_first_path';
    try {
      const first = sessionStorage.getItem(key);
      if (first === null) sessionStorage.setItem(key, pathname);
      else if (first !== pathname) sessionStorage.setItem('__zt_has_app_history', '1');
    } catch {
      /* 무시 */
    }
  }, [pathname]);
  return null;
}

export default function Providers({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } }),
  );
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <HistoryMarker />
        {children}
      </ToastProvider>
    </QueryClientProvider>
  );
}
