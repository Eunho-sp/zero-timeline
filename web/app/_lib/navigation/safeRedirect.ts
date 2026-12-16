// 로그인 후 이동 경로 검증 (신규). 앱 안 경로만 허용해 외부 사이트로 보내는 링크(오픈 리다이렉트)를 막는다.
export function toSafeInternalPath(value: string | null | undefined): string | null {
  if (!value) return null;
  if (!value.startsWith('/') || value.startsWith('//') || value.includes('\\')) return null;
  try {
    const url = new URL(value, 'http://internal.invalid');
    if (url.origin !== 'http://internal.invalid') return null;
    return url.pathname + url.search + url.hash;
  } catch {
    return null;
  }
}
