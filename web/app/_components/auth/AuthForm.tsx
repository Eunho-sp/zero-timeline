'use client';

// 로그인·회원가입 폼 (신규)
import { useEffect, useState, type FormEvent } from 'react';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';

import Button from '@/_components/ui/Button';
import { login, signup } from '@/_lib/api/auth';
import { getErrorMessage } from '@/_lib/api/client';
import { useUser } from '@/_lib/hooks/useUser';
import { toSafeInternalPath } from '@/_lib/navigation/safeRedirect';

export default function AuthForm({ mode }: { mode: 'login' | 'signup' }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { isLoggedIn, isAuthLoaded, signIn } = useUser();
  const isSignup = mode === 'signup';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [nickname, setNickname] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  // 로그인 후 돌아갈 곳 — 앱 안 경로만 허용
  const requested = searchParams.get('redirect_to') ?? searchParams.get('redirect');
  const next = toSafeInternalPath(requested) ?? '/chinba';
  const nextQuery = requested ? `?redirect_to=${encodeURIComponent(next)}` : '';

  useEffect(() => {
    if (isAuthLoaded && isLoggedIn) router.replace(next);
  }, [isAuthLoaded, isLoggedIn, next, router]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (pending) return; // 버튼을 연달아 눌러도 요청은 한 번만
    setError(null);

    if (isSignup && password.length < 8) {
      setError('비밀번호는 8자 이상이어야 합니다');
      return;
    }
    setPending(true);
    try {
      const result = isSignup
        ? await signup({ email: email.trim(), password, nickname: nickname.trim() })
        : await login({ email: email.trim(), password });
      signIn(result);
      router.replace(next);
    } catch (err) {
      setError(getErrorMessage(err, isSignup ? '가입하지 못했습니다' : '로그인하지 못했습니다'));
      setPending(false);
    }
  };

  const inputClass =
    'w-full rounded-xl border border-gray-200 px-4 py-3 text-sm outline-none focus:border-gray-900';

  return (
    <div className="mx-auto flex h-full w-full max-w-md flex-col justify-center overflow-y-auto bg-white px-6 py-10">
      <h1 className="text-2xl font-bold">타임라인</h1>
      <p className="mt-1 text-sm text-gray-500">안 되는 시간을 모아, 모두가 되는 시간으로 확정하세요</p>

      <form onSubmit={handleSubmit} className="mt-8 flex flex-col gap-3">
        <label className="text-xs font-bold text-gray-500" htmlFor="email">이메일</label>
        <input
          id="email" type="email" required autoComplete="email" className={inputClass}
          value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com"
        />

        {isSignup && (
          <>
            <label className="text-xs font-bold text-gray-500" htmlFor="nickname">닉네임</label>
            <input
              id="nickname" required maxLength={20} autoComplete="nickname" className={inputClass}
              value={nickname} onChange={(e) => setNickname(e.target.value)} placeholder="다른 참여자에게 보이는 이름"
            />
          </>
        )}

        <label className="text-xs font-bold text-gray-500" htmlFor="password">비밀번호</label>
        <input
          id="password" type="password" required maxLength={72} className={inputClass}
          autoComplete={isSignup ? 'new-password' : 'current-password'}
          value={password} onChange={(e) => setPassword(e.target.value)}
          placeholder={isSignup ? '8자 이상' : ''}
        />

        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>
        )}

        <Button type="submit" variant="primary" size="md" fullWidth disabled={pending}>
          {pending ? '처리 중...' : isSignup ? '가입하기' : '로그인'}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-gray-500">
        {isSignup ? '이미 계정이 있나요? ' : '처음이신가요? '}
        <Link href={`${isSignup ? '/login' : '/signup'}${nextQuery}`} className="font-bold text-gray-900 underline">
          {isSignup ? '로그인' : '회원가입'}
        </Link>
      </p>
    </div>
  );
}
