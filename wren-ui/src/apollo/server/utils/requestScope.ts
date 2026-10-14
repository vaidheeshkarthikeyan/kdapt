import { AsyncLocalStorage } from 'async_hooks';
import { User } from '@server/repositories/userRepository';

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
      // Anonymous (no auth required) → grant everything for legacy mode
      // so existing single-user installs continue to work unchanged.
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
    throw new Error(
      `Forbidden: this action requires '${permission}' permission (current role: ${role})`,
    );
  }
};
