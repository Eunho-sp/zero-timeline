// API 클라이언트 (신규). 주소는 상대 경로 '/api' — 배포에서는 nginx 가, 개발에서는 next dev 가 API 서버로 넘긴다.
import axios, { AxiosError } from 'axios';

import { clearAccessToken, getAccessToken } from '@/_lib/auth/tokenStore';

/** 원본 assetUrl 등이 가져다 쓰는 이름 */
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
});

api.interceptors.request.use((config) => {
  const token = getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    // 토큰이 만료·무효면 지우고 로그인 화면으로 보낸다 (로그인 요청 자체의 401 은 제외)
    const url = error.config?.url ?? '';
    if (error.response?.status === 401 && !url.startsWith('/auth/login') && typeof window !== 'undefined') {
      clearAccessToken();
      const here = window.location.pathname + window.location.search;
      if (!window.location.pathname.startsWith('/login') && !window.location.pathname.startsWith('/signup')) {
        window.location.replace(`/login?redirect_to=${encodeURIComponent(here)}`);
      }
    }
    return Promise.reject(error);
  },
);

/** 서버가 보낸 실패 이유(detail)를 화면에 보여줄 문장으로 바꾼다. */
export function getErrorMessage(err: unknown, fallback = '요청을 처리하지 못했습니다'): string {
  const detail = (err as AxiosError<{ detail?: unknown }>)?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  // 입력 형식 오류(422)는 항목별 목록으로 온다
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { loc?: unknown[]; msg?: string };
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : '';
    const labels: Record<string, string> = { email: '이메일', password: '비밀번호', nickname: '닉네임', title: '이름', dates: '날짜' };
    return `${labels[field] ?? field} 입력을 확인해주세요`;
  }
  if ((err as AxiosError)?.code === 'ERR_NETWORK') return '서버에 연결할 수 없습니다';
  return fallback;
}

export default api;
