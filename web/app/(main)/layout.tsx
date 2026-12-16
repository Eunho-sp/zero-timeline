'use client';

// 화면 틀 (신규). 원본 (main)/layout.tsx 의 배치(가운데 정렬 박스, 최대 폭 1366px, 탭 화면 상단 헤더)를 따르되
// 알리미 전용 부품(공지 사이드바, 알림 배지)은 뺐다. 헤더 오른쪽의 알림 종 자리에 로그인/로그아웃을 둔다.
import { Suspense } from 'react';

import { usePathname, useRouter } from 'next/navigation';
import { FiLogIn, FiLogOut } from 'react-icons/fi';

import { useUser } from '@/_lib/hooks/useUser';
import { getLoginUrl } from '@/_lib/utils/requireLogin';

// 원본 CHINBA_HEADER_PATHS 와 같은 경로에서만 헤더를 보여준다 (가이드 화면은 가져오지 않았다)
const CHINBA_HEADER_PATHS = new Set(['/chinba', '/chinba/team', '/chinba/my']);

function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const { isLoggedIn, isAuthLoaded, signOut } = useUser();
  const normalizedPath = pathname === '/' ? '/' : pathname.replace(/\/$/, '');
  if (!CHINBA_HEADER_PATHS.has(normalizedPath)) return null;

  return (
    <div className="shrink-0" style={{ touchAction: 'none' }}>
      <header className="relative flex min-h-[calc(4rem+var(--safe-area-top))] shrink-0 items-end justify-between bg-white px-5 pb-5 pt-safe">
        <div className="flex w-20 justify-start" />
        <div className="absolute left-1/2 -translate-x-1/2 transform">
          <h1 className="text-lg font-extrabold tracking-tight text-gray-900 whitespace-nowrap">타임라인</h1>
        </div>
        <div className="flex w-20 items-center justify-end">
          {isAuthLoaded &&
            (isLoggedIn ? (
              <button
                onClick={() => {
                  signOut();
                  router.replace('/chinba');
                }}
                className="rounded-full p-2 text-gray-600 transition-all hover:bg-gray-100"
                aria-label="로그아웃"
                title="로그아웃"
              >
                <FiLogOut size={19} />
              </button>
            ) : (
              <button
                onClick={() => router.push(getLoginUrl())}
                className="rounded-full p-2 text-gray-600 transition-all hover:bg-gray-100"
                aria-label="로그인"
                title="로그인"
              >
                <FiLogIn size={19} />
              </button>
            ))}
        </div>
      </header>
    </div>
  );
}

export default function MainLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="h-full w-full overflow-hidden bg-gray-50">
      <div className="mx-auto flex h-full w-full max-w-[1366px] md:shadow-xl">
        <div className="relative flex h-full w-full min-w-0 flex-1 flex-col overflow-hidden border-x border-gray-100 bg-white shadow-xl md:shadow-none">
          <Suspense fallback={null}>
            <Header />
          </Suspense>
          <div className="flex min-h-0 flex-1 flex-col overflow-hidden">{children}</div>
        </div>
      </div>
    </div>
  );
}
