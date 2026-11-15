import { getConfig } from '@server/config';
import {
  buildPermissions,
  requireAuthenticated,
  requirePermission,
  runWithRequestScope,
  RequestScope,
} from '../requestScope';

jest.mock('@server/config', () => ({ getConfig: jest.fn() }));

const mockConfig = (authRequired: boolean) =>
  (getConfig as jest.Mock).mockReturnValue({ authRequired });

const scopeFor = (overrides: Partial<RequestScope>): RequestScope => ({
  user: null,
  modelSetId: null,
  roleName: null,
  permissions: new Set(),
  ...overrides,
});

describe('buildPermissions', () => {
  it('grants everything to a system admin', () => {
    mockConfig(true);
    expect([...buildPermissions(true, null)].sort()).toEqual(
      ['admin', 'analyze', 'ask', 'model', 'view'].sort(),
    );
  });

  it('maps ModelSet roles to permissions', () => {
    mockConfig(true);
    expect([...buildPermissions(false, 'MODELER')].sort()).toEqual(
      ['analyze', 'ask', 'model', 'view'].sort(),
    );
    expect([...buildPermissions(false, 'ANALYST')].sort()).toEqual(
      ['analyze', 'ask', 'view'].sort(),
    );
    expect([...buildPermissions(false, 'EXPLORER')].sort()).toEqual(
      ['ask', 'view'].sort(),
    );
  });

  it('grants nothing without a role when auth is required', () => {
    mockConfig(true);
    expect(buildPermissions(false, null).size).toBe(0);
  });

  it('grants everything in anonymous (legacy) mode', () => {
    mockConfig(false);
    expect(buildPermissions(false, null).size).toBe(5);
  });
});

describe('requireAuthenticated', () => {
  it('rejects a request without a user when auth is required', async () => {
    mockConfig(true);
    await runWithRequestScope(scopeFor({}), async () => {
      expect(() => requireAuthenticated()).toThrow('Please sign in');
    });
  });

  it('passes a signed-in user', async () => {
    mockConfig(true);
    const user = { id: 1, email: 'balab@karyatech.com' } as any;
    await runWithRequestScope(scopeFor({ user }), async () => {
      expect(() => requireAuthenticated()).not.toThrow();
    });
  });

  it('lets an internal service call only its allowed operations', async () => {
    mockConfig(true);
    await runWithRequestScope(
      scopeFor({ isInternalService: true }),
      async () => {
        expect(() => requireAuthenticated('previewSql')).not.toThrow();
        expect(() => requireAuthenticated('deploy')).not.toThrow();
        expect(() => requireAuthenticated('listModelSets')).toThrow(
          'Please sign in',
        );
        expect(() => requireAuthenticated()).toThrow('Please sign in');
      },
    );
  });

  it('is a no-op in anonymous mode', async () => {
    mockConfig(false);
    await runWithRequestScope(scopeFor({}), async () => {
      expect(() => requireAuthenticated()).not.toThrow();
    });
  });
});

describe('requirePermission', () => {
  it('throws a FORBIDDEN error when the permission is missing', async () => {
    mockConfig(true);
    const scope = scopeFor({ permissions: new Set(['view']) });
    await runWithRequestScope(scope, async () => {
      let error: any;
      try {
        requirePermission('admin');
      } catch (err) {
        error = err;
      }
      expect(error?.extensions?.code).toBe('FORBIDDEN');
    });
  });
});
