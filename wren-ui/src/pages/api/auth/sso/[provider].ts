import { NextApiRequest, NextApiResponse } from 'next';
import { components } from '@/common';
import { getLogger } from '@server/utils';
import { buildCookie, getPublicBaseUrl } from '@server/utils/requestAuth';
import {
  SSO_CALLBACK_PATH,
  SSO_COOKIE_PATH,
  SSO_FLOW_COOKIE,
  SSO_FLOW_TTL_SECONDS,
  SSO_FROM_COOKIE,
  loginErrorRedirect,
  safeReturnPath,
} from '@server/utils/sso';

const logger = getLogger('API_SSO_START');

// GET /api/auth/sso/{microsoft|google}?from=/home — starts single sign-on:
// kdapt-auth builds the provider URL (state, nonce, PKCE) and a signed flow
// token, which we park in a short-lived HttpOnly cookie for the callback.
export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse,
) {
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' });
  }
  const provider = String(req.query.provider || '');
  const redirectUri = `${getPublicBaseUrl(req)}${SSO_CALLBACK_PATH}`;
  try {
    const { authorizationUrl, flowToken } =
      await components.authService.ssoStart(provider, redirectUri);
    // Lax: the cookies must come back on the provider's top-level redirect.
    const cookieOptions = {
      maxAge: SSO_FLOW_TTL_SECONDS,
      path: SSO_COOKIE_PATH,
      sameSite: 'Lax' as const,
    };
    res.setHeader('Set-Cookie', [
      buildCookie(req, SSO_FLOW_COOKIE, flowToken, cookieOptions),
      buildCookie(
        req,
        SSO_FROM_COOKIE,
        safeReturnPath(req.query.from),
        cookieOptions,
      ),
    ]);
    return res.redirect(302, authorizationUrl);
  } catch (err: any) {
    logger.warn(`SSO start (${provider}) failed: ${err.message}`);
    return res.redirect(302, loginErrorRedirect(err.message));
  }
}
