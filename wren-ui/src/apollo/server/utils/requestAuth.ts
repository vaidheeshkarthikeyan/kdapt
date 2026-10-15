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

const readCookie = (req: NextApiRequest, name: string): string | undefined => {
  if (req.cookies?.[name]) return req.cookies[name];
  const header = req.headers.cookie;
  if (!header) return undefined;
  for (const part of header.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return undefined;
};

const readBearer = (req: NextApiRequest): string | undefined => {
  const header = req.headers.authorization;
  if (header && /^bearer\s+/i.test(header)) {
    return header.replace(/^bearer\s+/i, '').trim() || undefined;
  }
  return undefined;
};

export const buildSessionCookie = (
  req: NextApiRequest,
  token: string | null,
  expiresAt?: string,
): string => {
  const secure =
    req.headers['x-forwarded-proto'] === 'https' ||
    Boolean((req.socket as any)?.encrypted);
  const maxAge = token
    ? Math.max(
        0,
        Math.floor(
          ((expiresAt ? new Date(expiresAt).getTime() : Date.now()) -
            Date.now()) /
            1000,
        ),
      )
    : 0;
  return [
    `${SESSION_COOKIE}=${token ? encodeURIComponent(token) : ''}`,
    'Path=/',
    'HttpOnly',
    'SameSite=Strict',
    `Max-Age=${maxAge}`,
    ...(secure ? ['Secure'] : []),
  ].join('; ');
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
  const modelSetIdHeader =
    (req.headers['x-model-set-id'] as string | undefined) ?? null;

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
