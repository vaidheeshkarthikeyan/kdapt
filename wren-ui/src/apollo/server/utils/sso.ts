// Shared constants/helpers for the single sign-on routes under
// src/pages/api/auth/sso/.

export const SSO_CALLBACK_PATH = '/api/auth/sso/callback';
// Flow cookies are only sent to the SSO routes.
export const SSO_COOKIE_PATH = '/api/auth/sso';
export const SSO_FLOW_COOKIE = 'kdapt_sso_flow';
export const SSO_FROM_COOKIE = 'kdapt_sso_from';
// Matches kdapt-auth's flow token lifetime.
export const SSO_FLOW_TTL_SECONDS = 600;

// Only same-site paths ("/x", not "//host" or "https://...") to avoid open
// redirects after sign-in.
export const safeReturnPath = (value: unknown): string =>
  typeof value === 'string' && /^\/(?!\/)/.test(value) ? value : '/';

export const loginErrorRedirect = (message: string): string =>
  `/login?sso_error=${encodeURIComponent(message || 'Single sign-on failed')}`;

// The browser-side login page picks the token up from the URL fragment
// (never sent to servers or proxy logs) and stores it like a password login.
export const loginSuccessRedirect = (payload: {
  accessToken: string;
  expiresAt: string;
  from: string;
}): string =>
  `/login#sso=${Buffer.from(JSON.stringify(payload)).toString('base64url')}`;
