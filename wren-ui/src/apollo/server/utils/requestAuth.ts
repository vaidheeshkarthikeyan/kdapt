import { timingSafeEqual } from 'crypto';
import { NextApiRequest, NextApiResponse } from 'next';
import { components } from '@/common';
import { getConfig } from '@server/config';
import { getLogger } from '@server/utils';
import {
  buildPermissions,
  Permission,
  RequestScope,
  runWithRequestScope,
} from './requestScope';

const logger = getLogger('REQUEST_AUTH');

// HttpOnly session cookie mirroring the bearer token. Browsers can't attach
// an Authorization header to EventSource streams or plain download links,
// so the REST/stream routes also accept this cookie. GraphQL deliberately
// does NOT accept it (bearer header only) to keep mutations CSRF-safe.
export const SESSION_COOKIE = 'kdapt_session';

const readBearer = (req: NextApiRequest): string | undefined => {
  const header = req.headers.authorization;
  if (header && /^bearer\s+/i.test(header)) {
    return header.replace(/^bearer\s+/i, '').trim() || undefined;
  }
  return undefined;
};

// True when the browser reached us over HTTPS (directly or via a proxy
// such as Caddy/nginx that sets X-Forwarded-Proto).
export const isHttpsRequest = (req: NextApiRequest): boolean =>
  String(req.headers['x-forwarded-proto'] || '')
    .split(',')[0]
    .trim() === 'https' || Boolean((req.socket as any)?.encrypted);

export const buildCookie = (
  req: NextApiRequest,
  name: string,
  value: string | null,
  {
    maxAge,
    path = '/',
    sameSite = 'Strict',
  }: { maxAge: number; path?: string; sameSite?: 'Strict' | 'Lax' },
): string =>
  [
    `${name}=${value ? encodeURIComponent(value) : ''}`,
    `Path=${path}`,
    'HttpOnly',
    `SameSite=${sameSite}`,
    `Max-Age=${value ? Math.max(0, Math.floor(maxAge)) : 0}`,
    ...(isHttpsRequest(req) ? ['Secure'] : []),
  ].join('; ');

export const buildSessionCookie = (
  req: NextApiRequest,
  token: string | null,
  expiresAt?: string,
): string =>
  buildCookie(req, SESSION_COOKIE, token, {
    maxAge:
      ((expiresAt ? new Date(expiresAt).getTime() : Date.now()) - Date.now()) /
      1000,
  });

export const readCookie = (
  req: NextApiRequest,
  name: string,
): string | undefined => {
  if (req.cookies?.[name]) return req.cookies[name];
  const header = req.headers.cookie;
  if (!header) return undefined;
  for (const part of header.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return undefined;
};

export const INTERNAL_TOKEN_HEADER = 'x-internal-token';

// Constant-time check of the service-to-service secret (INTERNAL_API_TOKEN).
const isInternalServiceRequest = (req: NextApiRequest): boolean => {
  const expected = getConfig().internalApiToken;
  const presented = req.headers[INTERNAL_TOKEN_HEADER];
  if (!expected || typeof presented !== 'string') return false;
  const a = Buffer.from(presented);
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
};

// External origin of the UI, e.g. https://kdapt.example.com. PUBLIC_URL is
// authoritative (set it in production); otherwise derive it from the
// proxy-forwarded / Host headers.
export const getPublicBaseUrl = (req: NextApiRequest): string => {
  const configured = getConfig().publicUrl;
  if (configured) return configured.replace(/\/+$/, '');
  const proto = isHttpsRequest(req) ? 'https' : 'http';
  const host =
    String(req.headers['x-forwarded-host'] || '')
      .split(',')[0]
      .trim() || req.headers.host;
  return `${proto}://${host}`;
};

// Resolve the auth/RBAC context for this HTTP request: verify JWT (if any),
// load the local user, pick the active ModelSet (header or user's last
// active), and compute permissions. When no valid token is present,
// scope.user is null; permissions are then "everything" in anonymous mode
// (AUTH_REQUIRED=false) and "nothing" when auth is required.
export const resolveRequestScope = async (
  req: NextApiRequest,
  { allowCookie }: { allowCookie: boolean },
): Promise<RequestScope> => {
  // Header (GraphQL / fetch) or ?modelSetId= (EventSource streams and
  // download links, which can't set headers). The role is looked up for
  // this user on that ModelSet, so naming another ModelSet grants nothing.
  const queryModelSetId = req.query?.modelSetId;
  const modelSetIdHeader =
    (req.headers['x-model-set-id'] as string | undefined) ??
    (typeof queryModelSetId === 'string' ? queryModelSetId : null);

  const bearerToken =
    readBearer(req) ??
    (allowCookie ? readCookie(req, SESSION_COOKIE) : undefined);

  let user = null;
  if (bearerToken) {
    try {
      user = await components.authService.resolveUserFromToken(bearerToken);
    } catch (err: any) {
      logger.warn(`Token resolution failed: ${err.message}`);
    }
  }

  let modelSetId: number | null = null;
  let roleName: string | null = null;

  if (modelSetIdHeader) {
    const parsed = parseInt(modelSetIdHeader, 10);
    if (!Number.isNaN(parsed)) modelSetId = parsed;
  }
  if (!modelSetId && user?.lastActiveProjectId) {
    modelSetId = user.lastActiveProjectId;
  }

  if (user && modelSetId) {
    const assignment =
      await components.userProjectRoleRepository.findForUserAndProject(
        user.id,
        modelSetId,
      );
    roleName = assignment?.roleName ?? null;
  }

  return {
    user,
    modelSetId,
    roleName,
    permissions: buildPermissions(user?.isAdmin ?? false, roleName),
    bearerToken,
    isInternalService: !user && isInternalServiceRequest(req),
  };
};

type ApiHandler = (
  req: NextApiRequest,
  res: NextApiResponse,
) => unknown | Promise<unknown>;

// Wrap a REST/stream API route: with AUTH_REQUIRED=true the caller must
// present a valid token (Authorization header or session cookie) and hold
// `permission` on the active ModelSet. The handler then runs inside the
// request scope so ModelSet-aware services see the caller's context.
export const withAuth =
  (
    handler: ApiHandler,
    { permission = 'view' }: { permission?: Permission } = {},
  ) =>
  async (req: NextApiRequest, res: NextApiResponse) => {
    const scope = await resolveRequestScope(req, { allowCookie: true });
    if (getConfig().authRequired) {
      if (!scope.user) {
        return res.status(401).json({ error: 'Authentication required' });
      }
      if (!scope.permissions.has(permission)) {
        return res
          .status(403)
          .json({ error: `This action requires '${permission}' permission` });
      }
    }
    return runWithRequestScope(scope, async () => {
      await handler(req, res);
    });
  };
