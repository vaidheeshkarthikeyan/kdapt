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

// EventSource streams, download links and plain fetches can't (or don't)
// send the x-model-set-id header GraphQL uses, so pass the active ModelSet
// in the URL; the server uses it to pick the user's role (requestAuth.ts).
export const withModelSetParam = (url: string): string => {
  const id = getActiveModelSetId();
  if (id === null) return url;
  return `${url}${url.includes('?') ? '&' : '?'}modelSetId=${id}`;
};

export const getStoredTokenExpiry = (): number | null => {
  if (!isBrowser()) return null;
  const expiresAt = window.localStorage.getItem(TOKEN_EXPIRY_KEY);
  const time = expiresAt ? new Date(expiresAt).getTime() : NaN;
  return Number.isNaN(time) ? null : time;
};

export const isAuthRequired = (): boolean => {
  return process.env.NEXT_PUBLIC_AUTH_REQUIRED === 'true';
};

// Self sign-up is closed by default when auth is on (admins invite users);
// set NEXT_PUBLIC_ALLOW_SIGNUP=true to show the signup page.
export const isSelfSignupAllowed = (): boolean => {
  return process.env.NEXT_PUBLIC_ALLOW_SIGNUP === 'true';
};

// Session expired or was revoked: drop the token and hard-navigate to the
// login page (a full reload also clears any in-memory Apollo state).
export const redirectToLogin = (): void => {
  if (!isBrowser()) return;
  clearStoredToken();
  const { pathname, search } = window.location;
  if (pathname.startsWith('/login')) return;
  const from = encodeURIComponent(`${pathname}${search}`);
  window.location.replace(`/login?from=${from}`);
};
