import { AsyncLocalStorage } from 'async_hooks';
import { User } from '@server/repositories/userRepository';
import { getConfig } from '@server/config';
import * as Errors from '@server/utils/error';

export type Permission =
  | 'view'
  | 'analyze' // create/edit threads, dashboards, reports
  | 'model' // edit Tables, relationships, MDL
  | 'admin'; // manage users, roles, model sets

export interface RequestScope {
  // Active user, or null in anonymous mode (AUTH_REQUIRED=false).
  user: User | null;
  // ModelSet (project) the request operates on. Null only for unauthenticated
  // bootstrap routes (login/signup/listModelSets).
  modelSetId: number | null;
  // Role name on this ModelSet, or null if not a member / anonymous.
  roleName: string | null;
  // Pre-computed permission set derived from role + isAdmin.
  permissions: Set<Permission>;
  // Bearer token from Authorization header (may be undefined in anon mode).
  bearerToken?: string;
  // Request came from an internal service holding INTERNAL_API_TOKEN (no
  // user). Only INTERNAL_SERVICE_OPERATIONS are allowed for it.
  isInternalService?: boolean;
  // Sets/clears the HttpOnly session cookie on the HTTP response (used by
  // login/logout so EventSource streams and download links are authorized).
  setSessionCookie?: (token: string | null, expiresAt?: string) => void;
}

const storage = new AsyncLocalStorage<RequestScope>();

export const getRequestScope = (): RequestScope | undefined =>
  storage.getStore();

export const runWithRequestScope = <T>(
  scope: RequestScope,
  fn: () => Promise<T>,
): Promise<T> => storage.run(scope, fn);

export const buildPermissions = (
  isAdmin: boolean,
  roleName: string | null,
): Set<Permission> => {
  const perms = new Set<Permission>();
  if (isAdmin) {
    perms.add('view');
    perms.add('analyze');
    perms.add('model');
    perms.add('admin');
    return perms;
  }
  switch (roleName) {
    case 'ADMIN':
      perms.add('view');
      perms.add('analyze');
      perms.add('model');
      perms.add('admin');
      break;
    case 'MODELER':
      perms.add('view');
      perms.add('analyze');
      perms.add('model');
      break;
    case 'ANALYST':
      perms.add('view');
      perms.add('analyze');
      break;
    case 'EXPLORER':
      perms.add('view');
      break;
    default:
      // No role on this ModelSet. With AUTH_REQUIRED=true that means no
      // access at all; in anonymous (legacy single-user) mode grant
      // everything so existing installs continue to work unchanged.
      if (getConfig().authRequired) break;
      perms.add('view');
      perms.add('analyze');
      perms.add('model');
      perms.add('admin');
  }
  return perms;
};

export const requireScope = (): RequestScope => {
  const scope = storage.getStore();
  if (!scope) {
    throw new Error(
      'Request scope is not set — middleware did not wrap this call',
    );
  }
  return scope;
};

export const requirePermission = (permission: Permission) => {
  const scope = requireScope();
  if (!scope.permissions.has(permission)) {
    const role = scope.roleName ?? 'no role';
    throw Errors.create(Errors.GeneralErrorCodes.FORBIDDEN, {
      customMessage: `Forbidden: this action requires '${permission}' permission (current role: ${role})`,
    });
  }
};

// GraphQL operations reachable without a signed-in user when
// AUTH_REQUIRED=true. Everything else is rejected by requireAuthenticated.
export const PUBLIC_OPERATIONS = new Set(['login', 'signup', 'logout', 'me']);

// Operations internal services may call with X-Internal-Token and no user:
// wren-ai-service dry-runs generated SQL (previewSql) and force-deploys the
// MDL at startup (deploy).
export const INTERNAL_SERVICE_OPERATIONS = new Set(['previewSql', 'deploy']);

export const requireAuthenticated = (operation?: string) => {
  if (!getConfig().authRequired) return;
  const scope = getRequestScope();
  if (scope?.user) return;
  if (
    scope?.isInternalService &&
    operation &&
    INTERNAL_SERVICE_OPERATIONS.has(operation)
  ) {
    return;
  }
  throw Errors.create(Errors.GeneralErrorCodes.UNAUTHENTICATED);
};
