'use client';

import { useEffect } from 'react';

import { useRouter } from 'next/navigation';

// 첫 화면은 일정 목록으로 보낸다 (로그인하지 않았으면 거기서 로그인 화면으로 이동)
export default function RootPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace('/chinba/');
  }, [router]);
  return null;
}
