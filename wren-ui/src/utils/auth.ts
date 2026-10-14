// Local-storage backed token + active-modelset persistence used by the
// Apollo client link and the auth/route guards.

const TOKEN_KEY = 'kdapt_auth_token';
const TOKEN_EXPIRY_KEY = 'kdapt_auth_token_expires_at';
const ACTIVE_MODEL_SET_KEY = 'kdapt_active_model_set';

const isBrowser = () => typeof window !== 'undefined';

export const getStoredToken = (): string | null => {
  if (!isBrowser()) return null;
  const expiresAt = window.localStorage.getItem(TOKEN_EXPIRY_KEY);
  if (expiresAt && new Date(expiresAt).getTime() < Date.now()) {
    clearStoredToken();
    return null;
  }
  return window.localStorage.getItem(TOKEN_KEY);
};

export const setStoredToken = (token: string, expiresAt: string): void => {
  if (!isBrowser()) return;
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(TOKEN_EXPIRY_KEY, expiresAt);
};

export const clearStoredToken = (): void => {
  if (!isBrowser()) return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(TOKEN_EXPIRY_KEY);
};

export const getActiveModelSetId = (): number | null => {
  if (!isBrowser()) return null;
  const raw = window.localStorage.getItem(ACTIVE_MODEL_SET_KEY);
  if (!raw) return null;
  const parsed = parseInt(raw, 10);
  return Number.isNaN(parsed) ? null : parsed;
};

export const setActiveModelSetId = (id: number | null): void => {
  if (!isBrowser()) return;
  if (id === null) {
    window.localStorage.removeItem(ACTIVE_MODEL_SET_KEY);
    return;
  }
  window.localStorage.setItem(ACTIVE_MODEL_SET_KEY, String(id));
};

export const isAuthRequired = (): boolean => {
  return process.env.NEXT_PUBLIC_AUTH_REQUIRED === 'true';
};
