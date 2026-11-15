import {
  Kind,
  ObjectTypeDefinitionNode,
  ObjectTypeExtensionNode,
} from 'graphql';
import { getConfig } from '@server/config';
import { typeDefs } from '@server/schema';
import {
  OPERATION_PERMISSIONS,
  ThreadLookup,
  enforceOperationAccess,
  threadAccessFor,
} from '../operationPermissions';
import {
  RequestScope,
  buildPermissions,
  runWithRequestScope,
} from '../requestScope';

jest.mock('@server/config', () => ({ getConfig: jest.fn() }));

const mockConfig = (authRequired: boolean) =>
  (getConfig as jest.Mock).mockReturnValue({ authRequired });

const scopeAs = (
  role: string | null,
  userId = 10,
  extra: Partial<RequestScope> = {},
): RequestScope => ({
  user: { id: userId, email: `u${userId}@karyatech.com` } as any,
  modelSetId: 1,
  roleName: role,
  permissions: buildPermissions(false, role),
  ...extra,
});

// thread 1 owned by user 10, thread 2 owned by user 20, thread 3 has no owner
const threads: ThreadLookup = {
  getThread: async (id) =>
    ({ 1: { createdByUserId: 10 }, 2: { createdByUserId: 20 }, 3: {} })[id] ??
    null,
  getResponse: async (id) => ({ threadId: id === 100 ? 1 : 2 }),
};

const run = (scope: RequestScope, op: string, args: any = {}) =>
  runWithRequestScope(scope, () => enforceOperationAccess(op, args, threads));

const rootFields = (typeName: string): string[] => {
  const fields: string[] = [];
  for (const def of typeDefs.definitions) {
    if (
      (def.kind === Kind.OBJECT_TYPE_DEFINITION ||
        def.kind === Kind.OBJECT_TYPE_EXTENSION) &&
      (def as ObjectTypeDefinitionNode | ObjectTypeExtensionNode).name.value ===
        typeName
    ) {
      for (const f of (def as ObjectTypeDefinitionNode).fields ?? []) {
        fields.push(f.name.value);
      }
    }
  }
  return fields;
};

describe('OPERATION_PERMISSIONS', () => {
  it('covers every Query and Mutation in the schema', () => {
    const all = [...rootFields('Query'), ...rootFields('Mutation')];
    expect(all.length).toBeGreaterThan(100);
    const missing = all.filter((f) => !(f in OPERATION_PERMISSIONS));
    expect(missing).toEqual([]);
  });
});

describe('enforceOperationAccess', () => {
  beforeEach(() => mockConfig(true));

  it('lets an Explorer browse and ask but not save or model', async () => {
    const explorer = scopeAs('EXPLORER');
    await expect(run(explorer, 'threads')).resolves.toBeUndefined();
    await expect(run(explorer, 'createAskingTask')).resolves.toBeUndefined();
    await expect(
      run(explorer, 'generateThreadResponseChart'),
    ).resolves.toBeUndefined();
    await expect(run(explorer, 'createDashboardItem')).rejects.toThrow(
      "requires 'analyze'",
    );
    await expect(run(explorer, 'previewSql')).rejects.toThrow(
      "requires 'analyze'",
    );
    await expect(run(explorer, 'updateModel')).rejects.toThrow(
      "requires 'model'",
    );
  });

  it('keeps knowledge and modeling for Modelers', async () => {
    await expect(run(scopeAs('ANALYST'), 'createInstruction')).rejects.toThrow(
      "requires 'model'",
    );
    await expect(
      run(scopeAs('MODELER'), 'createInstruction'),
    ).resolves.toBeUndefined();
    await expect(run(scopeAs('MODELER'), 'deploy')).resolves.toBeUndefined();
    await expect(run(scopeAs('MODELER'), 'inviteUser')).rejects.toThrow(
      "requires 'admin'",
    );
  });

  it('blocks everything but sign-in level calls without a role', async () => {
    const none = scopeAs(null);
    await expect(run(none, 'threads')).rejects.toThrow("requires 'view'");
    await expect(run(none, 'listModelSets')).resolves.toBeUndefined();
    await expect(run(none, 'setActiveModelSet')).resolves.toBeUndefined();
  });

  it('fails closed for an unmapped operation', async () => {
    await expect(run(scopeAs('MODELER'), 'someNewMutation')).rejects.toThrow(
      "requires 'admin'",
    );
  });

  it('lets the internal service dry-run SQL and deploy', async () => {
    const internal: RequestScope = {
      user: null,
      modelSetId: 1,
      roleName: null,
      permissions: new Set(),
      isInternalService: true,
    };
    await expect(run(internal, 'previewSql')).resolves.toBeUndefined();
    await expect(run(internal, 'deploy')).resolves.toBeUndefined();
    await expect(run(internal, 'createModel')).rejects.toThrow();
  });

  it('only lets the owner or an admin rename or delete a thread', async () => {
    const del = (id: number) => ({ where: { id } });
    await expect(
      run(scopeAs('EXPLORER', 10), 'deleteThread', del(1)),
    ).resolves.toBeUndefined();
    await expect(
      run(scopeAs('ANALYST', 10), 'deleteThread', del(2)),
    ).rejects.toThrow('Only the person who created this thread');
    await expect(
      run(scopeAs('MODELER', 10), 'updateThread', del(3)),
    ).rejects.toThrow('Only the person who created this thread');
    await expect(
      run(scopeAs('ADMIN', 10), 'deleteThread', del(3)),
    ).resolves.toBeUndefined();
  });

  it('lets Explorers add only to their own threads, Analysts to any', async () => {
    await expect(
      run(scopeAs('EXPLORER', 10), 'createThreadResponse', { threadId: 1 }),
    ).resolves.toBeUndefined();
    await expect(
      run(scopeAs('EXPLORER', 10), 'createThreadResponse', { threadId: 2 }),
    ).rejects.toThrow('only its creator or an Analyst');
    await expect(
      run(scopeAs('EXPLORER', 10), 'adjustThreadResponseChart', {
        responseId: 200,
      }),
    ).rejects.toThrow('only its creator or an Analyst');
    await expect(
      run(scopeAs('ANALYST', 10), 'createThreadResponse', { threadId: 2 }),
    ).resolves.toBeUndefined();
  });

  it('allows everything in anonymous mode', async () => {
    mockConfig(false);
    await expect(
      run(scopeAs(null), 'deleteThread', { where: { id: 2 } }),
    ).resolves.toBeUndefined();
    expect(threadAccessFor(99)).toEqual({ canManage: true, canEdit: true });
  });
});
