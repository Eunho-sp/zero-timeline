'use client';

// 로그인 사용자 (신규). 원본 useUser 는 OAuth·네이티브 앱 초기화에 묶여 있어 가져오지 않았다.
// 가져온 화면이 수정 없이 돌도록 원본과 같은 모양({ user, isLoggedIn, isAuthLoaded })을 돌려주고,
// 원본처럼 zustand 스토어(useUserStore)에도 사용자를 넣어 준다.
import { useCallback, useEffect, useSyncExternalStore } from 'react';

import { useQuery, useQueryClient } from '@tanstack/react-query';

import { getMe, type AuthUser, type TokenResponse } from '@/_lib/api/auth';
import { clearAccessToken, hasAccessToken, setAccessToken } from '@/_lib/auth/tokenStore';
import { useUserStore } from '@/_lib/store/useUserStore';
import type { UserProfile } from '@/_types/user';

const subscribe = (onChange: () => void) => {
  window.addEventListener('storage', onChange);
  window.addEventListener('zt:auth', onChange);
  return () => {
    window.removeEventListener('storage', onChange);
    window.removeEventListener('zt:auth', onChange);
  };
};

/** 서버의 사용자 응답을 원본 화면이 쓰는 UserProfile 모양으로 맞춘다. 이 서비스에 없는 항목은 빈 값. */
function toUserProfile(user: AuthUser): UserProfile {
  return {
    id: user.id,
    email: user.email,
    nickname: user.nickname,
    created_at: user.created_at,
    username: null,
    dept_code: null,
    school: '',
    admission_year: null,
    profile_image: null,
    role: 'user',
    user_type: 'student',
    keyword_notice_seen_at: null,
  };
}

/** 브라우저에서 토큰 유무를 읽었는지. 원본 providers 의 useAuthInitialized 와 같은 역할. */
export function useAuthInitialized(): boolean {
  return useSyncExternalStore<boolean | null>(subscribe, hasAccessToken, () => null) !== null;
}

export function useUser() {
  const queryClient = useQueryClient();
  const setStoreUser = useUserStore((state) => state.setUser);
  // 정적 빌드 시점에는 토큰을 알 수 없으므로 null — 브라우저에서 읽은 뒤에야 "확인 완료"가 된다
  const tokenState = useSyncExternalStore<boolean | null>(subscribe, hasAccessToken, () => null);

  const query = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: async () => toUserProfile(await getMe()),
    enabled: tokenState === true,
    staleTime: 1000 * 60 * 5,
    retry: false,
  });
  const user = tokenState ? (query.data ?? null) : null;

  useEffect(() => {
    setStoreUser(user);
  }, [user, setStoreUser]);

  const signIn = useCallback(
    (result: TokenResponse) => {
      setAccessToken(result.access_token);
      queryClient.clear(); // 이전 사용자의 캐시가 섞이지 않게 비운다
      queryClient.setQueryData(['auth', 'me'], toUserProfile(result.user));
      window.dispatchEvent(new Event('zt:auth'));
    },
    [queryClient],
  );

  const signOut = useCallback(() => {
    clearAccessToken();
    queryClient.clear();
    window.dispatchEvent(new Event('zt:auth'));
  }, [queryClient]);

  return {
    user,
    isLoggedIn: tokenState === true && !!user,
    isAuthLoaded: tokenState !== null && !(tokenState && query.isLoading),
    signIn,
    signOut,
  };
}
