import { NextApiRequest, NextApiResponse } from 'next';
import { components } from '@/common';
import { getLogger } from '@server/utils';
import {
  buildCookie,
  buildSessionCookie,
  getPublicBaseUrl,
  readCookie,
} from '@server/utils/requestAuth';
import {
  SSO_CALLBACK_PATH,
  SSO_COOKIE_PATH,
  SSO_FLOW_COOKIE,
  SSO_FROM_COOKIE,
  loginErrorRedirect,
  loginSuccessRedirect,
  safeReturnPath,
} from '@server/utils/sso';

const logger = getLogger('API_SSO_CALLBACK');

// GET /api/auth/sso/callback?code=...&state=... — the provider redirects
// here. kdapt-auth verifies everything and issues the usual session token.
export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse,
) {
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' });
  }
  const flowToken = readCookie(req, SSO_FLOW_COOKIE);
  const from = safeReturnPath(readCookie(req, SSO_FROM_COOKIE));
  const clearFlowCookies = [SSO_FLOW_COOKIE, SSO_FROM_COOKIE].map((name) =>
    buildCookie(req, name, null, { maxAge: 0, path: SSO_COOKIE_PATH }),
  );

  const { code, state, error, error_description: errorDescription } = req.query;
  if (error) {
    res.setHeader('Set-Cookie', clearFlowCookies);
    const message =
      error === 'access_denied'
        ? 'Sign-in was cancelled'
        : String(errorDescription || error);
    return res.redirect(302, loginErrorRedirect(message));
  }
  if (!flowToken || typeof code !== 'string' || typeof state !== 'string') {
    res.setHeader('Set-Cookie', clearFlowCookies);
    return res.redirect(
      302,
      loginErrorRedirect('Sign-in session expired — please try again'),
    );
  }

  try {
    const result = await components.authService.ssoComplete({
      flowToken,
      code,
      state,
      redirectUri: `${getPublicBaseUrl(req)}${SSO_CALLBACK_PATH}`,
    });
    res.setHeader('Set-Cookie', [
      ...clearFlowCookies,
      buildSessionCookie(req, result.accessToken, result.expiresAt),
    ]);
    return res.redirect(
      302,
      loginSuccessRedirect({
        accessToken: result.accessToken,
        expiresAt: result.expiresAt,
        from,
      }),
    );
  } catch (err: any) {
    logger.warn(`SSO callback failed: ${err.message}`);
    res.setHeader('Set-Cookie', clearFlowCookies);
    return res.redirect(302, loginErrorRedirect(err.message));
  }
}
