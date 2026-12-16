import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';

import Providers from './providers';

import './globals.css';

export const metadata: Metadata = {
  title: '타임라인 — 모임 시간 정하기',
  description: '후보 날짜를 열고, 안 되는 시간을 모아, 모두가 되는 시간으로 확정하는 일정 조율 서비스',
};

export const viewport: Viewport = { width: 'device-width', initialScale: 1 };

// 원본 루트 레이아웃의 body / main 배치를 그대로 따른다 (알리미 전용 분석·서비스워커·폰트 설정은 제외)
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko" suppressHydrationWarning>
      <body className="flex h-dvh flex-col bg-gray-50 text-gray-900">
        <Providers>
          <main className="flex-1 min-h-0 overflow-hidden">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
