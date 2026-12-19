import type { AuthUser } from '../../types';

const TOKEN_KEY = 'ws_family_access_token';
const EXPIRY_KEY = 'ws_family_token_exp';
const USER_KEY = 'ws_family_user';

export interface StoredSession {
  accessToken: string;
  expiresAtMs: number;
  user: AuthUser;
}

export function saveFamilySession(session: StoredSession): void {
  window.sessionStorage.setItem(TOKEN_KEY, session.accessToken);
  window.sessionStorage.setItem(EXPIRY_KEY, String(session.expiresAtMs));
  window.sessionStorage.setItem(USER_KEY, JSON.stringify(session.user));
}

export function loadFamilySession(): StoredSession | null {
  const accessToken = window.sessionStorage.getItem(TOKEN_KEY);
  const expRaw = window.sessionStorage.getItem(EXPIRY_KEY);
  const userRaw = window.sessionStorage.getItem(USER_KEY);
  if (!accessToken || !expRaw || !userRaw) {
    return null;
  }
  const expiresAtMs = Number(expRaw);
  if (!Number.isFinite(expiresAtMs) || Date.now() >= expiresAtMs) {
    clearFamilySession();
    return null;
  }
  try {
    const user = JSON.parse(userRaw) as AuthUser;
    return { accessToken, expiresAtMs, user };
  } catch {
    clearFamilySession();
    return null;
  }
}

export function clearFamilySession(): void {
  window.sessionStorage.removeItem(TOKEN_KEY);
  window.sessionStorage.removeItem(EXPIRY_KEY);
  window.sessionStorage.removeItem(USER_KEY);
}
