/**
 * Role-based access for every GraphQL root field.
 *
 * Each Query/Mutation is mapped to the permission it needs on the active
 * ModelSet (see buildPermissions in requestScope.ts for what each role holds):
 *
 *   EXPLORER  view, ask                 browse, ask questions, explore answers
 *   ANALYST   + analyze                 save & share: dashboards, reports, SQL
 *   MODELER   + model                   semantic model, knowledge, deploy
 *   ADMIN     + admin                   users, roles, ModelSets, data sources
 *
 * 'public' fields need no sign-in; 'authenticated' fields need a user but no
 * role on the active ModelSet (e.g. switching ModelSet, changing password).
 *
 * Thread rules add an ownership check on top of the permission:
 *   manage  rename / delete      owner or admin
 *   write   follow-ups, edits,   owner, admin, or anyone with 'analyze'
 *           settings on a thread
 *
 * A test asserts every resolver field is listed here, so a new operation
 * can't ship without a decision about who may call it.
 */
import { getConfig } from '@server/config';
import * as Errors from '@server/utils/error';
import {
  INTERNAL_SERVICE_OPERATIONS,
  Permission,
  getRequestScope,
  requirePermission,
} from './requestScope';

export type OperationAccess = Permission | 'public' | 'authenticated';

export const OPERATION_PERMISSIONS: Record<string, OperationAccess> = {
  // ── Queries ──────────────────────────────────────────────────────────
  me: 'public',
  listModelSets: 'authenticated',
  modelSet: 'authenticated',
  activeModelSet: 'authenticated',
  myAccess: 'authenticated',
  listRoles: 'authenticated',

  onboardingStatus: 'view',
  settings: 'view',
  listModels: 'view',
  model: 'view',
  modelSync: 'view',
  diagram: 'view',
  listViews: 'view',
  view: 'view',
  askingTask: 'view',
  adjustmentTask: 'view',
  suggestedQuestions: 'view',
  instantRecommendedQuestions: 'view',
  getThreadRecommendationQuestions: 'view',
  getProjectRecommendationQuestions: 'view',
  thread: 'view',
  threads: 'view',
  threadSettings: 'view',
  threadResponse: 'view',
  nativeSql: 'view',
  pivotSuggestionResult: 'view',
  learningRecord: 'view',
  dashboard: 'view',
  dashboardItems: 'view',
  sqlPairs: 'view',
  instructions: 'view',
  reportTemplates: 'view',
  reportTemplate: 'view',
  savedReports: 'view',
  savedReport: 'view',
  savedFullReports: 'view',
  savedFullReport: 'view',
  savedDrillDowns: 'view',
  savedDrillDown: 'view',

  listDataSourceTables: 'model',
  autoGenerateRelation: 'model',
  schemaChange: 'model',
  getMDL: 'model',
  apiHistory: 'model',
  listModelSetSnapshots: 'model',

  listDataSources: 'admin',
  dataSource: 'admin',
  listUsers: 'admin',
  listProjectMembers: 'admin',

  // ── Mutations ────────────────────────────────────────────────────────
  signup: 'public',
  login: 'public',
  logout: 'public',
  changePassword: 'authenticated',
  setActiveModelSet: 'authenticated',
  saveLearningRecord: 'authenticated',

  // reading data behind answers and dashboards
  previewData: 'view',
  previewBreakdownData: 'view',
  fullRecords: 'view',
  countRecords: 'view',
  previewItemSQL: 'view',
  previewViewData: 'view',

  // asking and exploring
  createAskingTask: 'ask',
  cancelAskingTask: 'ask',
  rerunAskingTask: 'ask',
  createInstantRecommendedQuestions: 'ask',
  generateThreadRecommendationQuestions: 'ask',
  generateProjectRecommendationQuestions: 'ask',
  addProjectRecommendationQuestions: 'ask',
  createThread: 'ask',
  updateThread: 'ask', // + thread manage
  deleteThread: 'ask', // + thread manage
  createThreadResponse: 'ask', // + thread write
  adjustThreadResponse: 'ask', // + thread write
  cancelAdjustmentTask: 'ask',
  rerunAdjustmentTask: 'ask',
  generateThreadResponseBreakdown: 'ask',
  generateThreadResponseAnswer: 'ask',
  generateThreadResponseChart: 'ask',
  generateThreadResponseNewChart: 'ask',
  generatePivotSuggestion: 'ask',
  generateThreadResponseForecast: 'ask',
  generateThreadResponseFullReport: 'ask',
  generateThreadResponseDrillDown: 'ask',
  adjustThreadResponseChart: 'ask', // + thread write
  adjustThreadResponseNewChart: 'ask', // + thread write
  adjustThreadResponseDrillDown: 'ask', // + thread write
  updateThreadResponseDrillDownConfig: 'ask', // + thread write
  restoreThreadResponseDrillDown: 'ask', // + thread write
  setThreadSettings: 'ask', // + thread write
  refreshThreadCache: 'ask', // + thread write

  // saving and sharing
  updateThreadResponse: 'analyze', // edit an answer's SQL; + thread write
  previewSql: 'analyze', // run hand-written SQL
  createDashboardItem: 'analyze',
  updateDashboardItem: 'analyze',
  deleteDashboardItem: 'analyze',
  updateDashboardItemLayouts: 'analyze',
  setDashboardSchedule: 'analyze',
  createReportTemplate: 'analyze',
  updateReportTemplate: 'analyze',
  deleteReportTemplate: 'analyze',
  duplicateReportTemplate: 'analyze',
  createSavedReport: 'analyze',
  updateSavedReport: 'analyze',
  deleteSavedReport: 'analyze',
  createSavedFullReport: 'analyze',
  updateSavedFullReport: 'analyze',
  deleteSavedFullReport: 'analyze',
  createSavedDrillDown: 'analyze',
  updateSavedDrillDown: 'analyze',
  deleteSavedDrillDown: 'analyze',

  // semantic model and knowledge
  deploy: 'model',
  saveTables: 'model',
  saveRelations: 'model',
  createModel: 'model',
  updateModel: 'model',
  deleteModel: 'model',
  previewModelData: 'model',
  updateModelMetadata: 'model',
  triggerDataSourceDetection: 'model',
  resolveSchemaChange: 'model',
  createCalculatedField: 'model',
  validateCalculatedField: 'model',
  updateCalculatedField: 'model',
  deleteCalculatedField: 'model',
  generateCalculatedFieldExpression: 'model',
  createRelation: 'model',
  updateRelation: 'model',
  deleteRelation: 'model',
  createView: 'model',
  deleteView: 'model',
  validateView: 'model',
  updateViewMetadata: 'model',
  updateCurrentProject: 'model',
  createSqlPair: 'model',
  updateSqlPair: 'model',
  deleteSqlPair: 'model',
  generateQuestion: 'model',
  modelSubstitute: 'model',
  createInstruction: 'model',
  updateInstruction: 'model',
  deleteInstruction: 'model',
  restoreModelSetFromSnapshot: 'model',
  deleteModelSetSnapshot: 'model',
  uploadModelSetSnapshot: 'model',

  // administration
  saveDataSource: 'admin',
  startSampleDataset: 'admin',
  updateDataSource: 'admin',
  resetCurrentProject: 'admin',
  createModelSet: 'admin',
  renameModelSet: 'admin',
  deleteModelSet: 'admin',
  createDataSource: 'admin',
  updateDataSourceCredentials: 'admin',
  deleteDataSource: 'admin',
  cleanupOrphanedDataSources: 'admin',
  inviteUser: 'admin',
  assignRole: 'admin',
  removeRole: 'admin',
  deleteUser: 'admin',
};

// ── Thread ownership ───────────────────────────────────────────────────

export type ThreadRule = 'manage' | 'write';

type ThreadTarget = { threadId: number } | { responseId: number };

const THREAD_RULES: Record<
  string,
  { rule: ThreadRule; target: (args: any) => ThreadTarget | null }
> = {
  updateThread: { rule: 'manage', target: (a) => ({ threadId: a?.where?.id }) },
  deleteThread: { rule: 'manage', target: (a) => ({ threadId: a?.where?.id }) },
  createThreadResponse: {
    rule: 'write',
    target: (a) => ({ threadId: a?.threadId }),
  },
  setThreadSettings: {
    rule: 'write',
    target: (a) => ({ threadId: a?.threadId }),
  },
  refreshThreadCache: {
    rule: 'write',
    target: (a) => ({ threadId: a?.threadId }),
  },
  updateThreadResponse: {
    rule: 'write',
    target: (a) => ({ responseId: a?.where?.id }),
  },
  adjustThreadResponse: {
    rule: 'write',
    target: (a) => ({ responseId: a?.responseId }),
  },
  adjustThreadResponseChart: {
    rule: 'write',
    target: (a) => ({ responseId: a?.responseId }),
  },
  adjustThreadResponseNewChart: {
    rule: 'write',
    target: (a) => ({ responseId: a?.responseId }),
  },
  adjustThreadResponseDrillDown: {
    rule: 'write',
    target: (a) => ({ responseId: a?.responseId }),
  },
  updateThreadResponseDrillDownConfig: {
    rule: 'write',
    target: (a) => ({ responseId: a?.responseId }),
  },
  restoreThreadResponseDrillDown: {
    rule: 'write',
    target: (a) => ({ responseId: a?.responseId }),
  },
};

export interface ThreadLookup {
  getThread(
    threadId: number,
  ): Promise<{ createdByUserId?: number | null } | null>;
  getResponse(responseId: number): Promise<{ threadId: number } | null>;
}

export interface ThreadAccess {
  canManage: boolean; // rename, delete
  canEdit: boolean; // follow-ups, edits, settings
}

/** What the current user may do with a thread owned by `ownerId`. */
export const threadAccessFor = (
  ownerId: number | null | undefined,
): ThreadAccess => {
  if (!getConfig().authRequired) return { canManage: true, canEdit: true };
  const scope = getRequestScope();
  const perms = scope?.permissions ?? new Set<Permission>();
  const isAdmin = perms.has('admin');
  const isOwner =
    !!scope?.user && ownerId !== null && ownerId === scope.user.id;
  return {
    canManage: isAdmin || isOwner,
    canEdit: isAdmin || (isOwner && perms.has('ask')) || perms.has('analyze'),
  };
};

const forbidden = (message: string) =>
  Errors.create(Errors.GeneralErrorCodes.FORBIDDEN, {
    customMessage: message,
  });

/**
 * Check the active user may run `operation`. Throws FORBIDDEN otherwise.
 * Called for every root field after the sign-in check.
 */
export const enforceOperationAccess = async (
  operation: string,
  args: any,
  threads: ThreadLookup,
): Promise<void> => {
  if (!getConfig().authRequired) return;
  const access = OPERATION_PERMISSIONS[operation];
  if (access === undefined) {
    // Fail closed: an unlisted operation is admin-only until it is mapped.
    requirePermission('admin');
    return;
  }
  if (access === 'public' || access === 'authenticated') return;

  const scope = getRequestScope();
  if (scope?.isInternalService && INTERNAL_SERVICE_OPERATIONS.has(operation)) {
    return;
  }
  requirePermission(access);

  const threadRule = THREAD_RULES[operation];
  if (!threadRule) return;
  const target = threadRule.target(args);
  let threadId: number | undefined;
  if (target && 'responseId' in target && target.responseId) {
    threadId = (await threads.getResponse(target.responseId))?.threadId;
  } else if (target && 'threadId' in target) {
    threadId = target.threadId;
  }
  if (!threadId) return; // let the resolver report the missing record
  const thread = await threads.getThread(threadId);
  if (!thread) return;
  const allowed = threadAccessFor(thread.createdByUserId);
  if (threadRule.rule === 'manage' && !allowed.canManage) {
    throw forbidden(
      'Only the person who created this thread, or an admin, can rename or delete it',
    );
  }
  if (threadRule.rule === 'write' && !allowed.canEdit) {
    throw forbidden(
      "You can explore this thread's answers, but only its creator or an Analyst can add to or change it",
    );
  }
};
