// 인증 API (신규)
import api from './client';

export interface AuthUser {
  id: number;
  email: string;
  nickname: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export async function signup(data: { email: string; password: string; nickname: string }): Promise<TokenResponse> {
  const res = await api.post('/auth/signup', data);
  return res.data;
}

export async function login(data: { email: string; password: string }): Promise<TokenResponse> {
  const res = await api.post('/auth/login', data);
  return res.data;
}

export async function getMe(): Promise<AuthUser> {
  const res = await api.get('/auth/me');
  return res.data;
}

export async function updateNickname(nickname: string): Promise<AuthUser> {
  const res = await api.patch('/auth/me', { nickname });
  return res.data;
}
