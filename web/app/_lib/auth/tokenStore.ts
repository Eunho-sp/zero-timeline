// 액세스 토큰 보관 (신규). 원본은 네이티브 앱·리프레시 토큰까지 다뤘지만 여기서는 브라우저 저장소 하나만 쓴다.
const KEY = 'zt:access-token';

export function getAccessToken(): string | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function hasAccessToken(): boolean {
  return !!getAccessToken();
}

export function setAccessToken(token: string): void {
  try {
    window.localStorage.setItem(KEY, token);
  } catch {
    /* 저장소를 쓸 수 없는 환경이면 로그인 상태가 유지되지 않을 뿐이다 */
  }
}

export function clearAccessToken(): void {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    /* 무시 */
  }
}
