import GraphQLJSON from 'graphql-type-json';
import { ProjectResolver } from './resolvers/projectResolver';
import { ModelResolver } from './resolvers/modelResolver';
import { AskingResolver } from './resolvers/askingResolver';
import { DiagramResolver } from './resolvers/diagramResolver';
import { LearningResolver } from './resolvers/learningResolver';
import { DashboardResolver } from './resolvers/dashboardResolver';
import { SqlPairResolver } from './resolvers/sqlPairResolver';
import { InstructionResolver } from './resolvers/instructionResolver';
import { ApiHistoryResolver } from './resolvers/apiHistoryResolver';
import { convertColumnType } from '@server/utils';
import { IContext } from '@server/types';
import { DialectSQLScalar } from './scalars';
import { ThreadSettingsResolver } from './resolvers/threadSettingsResolver';
import { ReportTemplateResolver } from './resolvers/reportTemplateResolver';
import { SavedReportResolver } from './resolvers/savedReportResolver';
import { SavedFullReportResolver } from './resolvers/savedFullReportResolver';
import { SavedDrillDownResolver } from './resolvers/savedDrillDownResolver';
import { AuthResolver } from './resolvers/authResolver';
import { UserResolver } from './resolvers/userResolver';
import { ModelSetResolver } from './resolvers/modelSetResolver';
import { DataSourceResolver } from './resolvers/dataSourceResolver';
import { ModelSetSnapshotResolver } from './resolvers/modelSetSnapshotResolver';
import {
  PUBLIC_OPERATIONS,
  getRequestScope,
  requireAuthenticated,
} from './utils/requestScope';
import {
  enforceOperationAccess,
  threadAccessFor,
} from './utils/operationPermissions';

const projectResolver = new ProjectResolver();
const modelResolver = new ModelResolver();
const askingResolver = new AskingResolver();
const diagramResolver = new DiagramResolver();
const learningResolver = new LearningResolver();
const dashboardResolver = new DashboardResolver();
const sqlPairResolver = new SqlPairResolver();
const instructionResolver = new InstructionResolver();
const apiHistoryResolver = new ApiHistoryResolver();
const threadSettingsResolver = new ThreadSettingsResolver();
const reportTemplateResolver = new ReportTemplateResolver();
const savedReportResolver = new SavedReportResolver();
const savedFullReportResolver = new SavedFullReportResolver();
const savedDrillDownResolver = new SavedDrillDownResolver();
const authResolver = new AuthResolver();
const userResolver = new UserResolver();
const modelSetResolver = new ModelSetResolver();
const dataSourceResolver = new DataSourceResolver();
const modelSetSnapshotResolver = new ModelSetSnapshotResolver();
const resolvers = {
  JSON: GraphQLJSON,
  DialectSQL: DialectSQLScalar,
  Query: {
    listDataSourceTables: projectResolver.listDataSourceTables,
    autoGenerateRelation: projectResolver.autoGenerateRelation,
    listModels: modelResolver.listModels,
    model: modelResolver.getModel,
    onboardingStatus: projectResolver.getOnboardingStatus,
    modelSync: modelResolver.checkModelSync,
    diagram: diagramResolver.getDiagram,
    schemaChange: projectResolver.getSchemaChange,

    // Ask
    askingTask: askingResolver.getAskingTask,
    suggestedQuestions: askingResolver.getSuggestedQuestions,
    instantRecommendedQuestions: askingResolver.getInstantRecommendedQuestions,

    // Adjustment
    adjustmentTask: askingResolver.getAdjustmentTask,

    // Thread
    thread: askingResolver.getThread,
    threads: askingResolver.listThreads,
    threadSettings: threadSettingsResolver.getThreadSettings,
    threadResponse: askingResolver.getResponse,
    nativeSql: modelResolver.getNativeSql,
    pivotSuggestionResult: askingResolver.pivotSuggestionResult,

    // Views
    listViews: modelResolver.listViews,
    view: modelResolver.getView,

    // Settings
    settings: projectResolver.getSettings,
    getMDL: modelResolver.getMDL,

    // Learning
    learningRecord: learningResolver.getLearningRecord,

    // Recommendation questions
    getThreadRecommendationQuestions:
      askingResolver.getThreadRecommendationQuestions,
    getProjectRecommendationQuestions:
      projectResolver.getProjectRecommendationQuestions,

    // Dashboard
    dashboardItems: dashboardResolver.getDashboardItems,
    dashboard: dashboardResolver.getDashboard,

    // SQL Pairs
    sqlPairs: sqlPairResolver.getProjectSqlPairs,
    // Instructions
    instructions: instructionResolver.getInstructions,

    // API History
    apiHistory: apiHistoryResolver.getApiHistory,

    // Report Templates
    reportTemplates: reportTemplateResolver.listReportTemplates,
    reportTemplate: reportTemplateResolver.getReportTemplate,

    // Saved Reports
    savedReports: savedReportResolver.listSavedReports,
    savedReport: savedReportResolver.getSavedReport,

    // Saved Full Reports
    savedFullReports: savedFullReportResolver.listSavedFullReports,
    savedFullReport: savedFullReportResolver.getSavedFullReport,

    // Saved Drill Downs
    savedDrillDowns: savedDrillDownResolver.listSavedDrillDowns,
    savedDrillDown: savedDrillDownResolver.getSavedDrillDown,

    // Auth & RBAC
    me: authResolver.me,
    listModelSets: modelSetResolver.listModelSets,
    modelSet: modelSetResolver.modelSet,
    activeModelSet: modelSetResolver.activeModelSet,
    listDataSources: dataSourceResolver.listDataSources,
    dataSource: dataSourceResolver.dataSource,
    listUsers: userResolver.listUsers,
    listRoles: userResolver.listRoles,
    // Role and permissions on the active ModelSet, for the UI to show or
    // hide actions. The server enforces them regardless.
    myAccess: () => {
      const scope = getRequestScope();
      return {
        modelSetId: scope?.modelSetId ?? null,
        roleName: scope?.roleName ?? null,
        permissions: [...(scope?.permissions ?? [])],
      };
    },
    listProjectMembers: userResolver.listProjectMembers,

    // Model Set Snapshots (KDAPT)
    listModelSetSnapshots: modelSetSnapshotResolver.listModelSetSnapshots,
  },
  Mutation: {
    deploy: modelResolver.deploy,
    saveDataSource: projectResolver.saveDataSource,
    startSampleDataset: projectResolver.startSampleDataset,
    saveTables: projectResolver.saveTables,
    saveRelations: projectResolver.saveRelations,
    createModel: modelResolver.createModel,
    updateModel: modelResolver.updateModel,
    deleteModel: modelResolver.deleteModel,
    previewModelData: modelResolver.previewModelData,
    updateModelMetadata: modelResolver.updateModelMetadata,
    triggerDataSourceDetection: projectResolver.triggerDataSourceDetection,
    resolveSchemaChange: projectResolver.resolveSchemaChange,

    // calculated field
    createCalculatedField: modelResolver.createCalculatedField,
    validateCalculatedField: modelResolver.validateCalculatedField,
    updateCalculatedField: modelResolver.updateCalculatedField,
    deleteCalculatedField: modelResolver.deleteCalculatedField,
    generateCalculatedFieldExpression:
      modelResolver.generateCalculatedFieldExpression,

    // relation
    createRelation: modelResolver.createRelation,
    updateRelation: modelResolver.updateRelation,
    deleteRelation: modelResolver.deleteRelation,

    // Ask
    createAskingTask: askingResolver.createAskingTask,
    cancelAskingTask: askingResolver.cancelAskingTask,
    createInstantRecommendedQuestions:
      askingResolver.createInstantRecommendedQuestions,
    rerunAskingTask: askingResolver.rerunAskingTask,

    // Adjustment
    adjustThreadResponse: askingResolver.adjustThreadResponse,
    cancelAdjustmentTask: askingResolver.cancelAdjustThreadResponseAnswer,
    rerunAdjustmentTask: askingResolver.rerunAdjustThreadResponseAnswer,

    // Thread
    createThread: askingResolver.createThread,
    updateThread: askingResolver.updateThread,
    deleteThread: askingResolver.deleteThread,
    createThreadResponse: askingResolver.createThreadResponse,
    updateThreadResponse: askingResolver.updateThreadResponse,
    previewData: askingResolver.previewData,
    previewBreakdownData: askingResolver.previewBreakdownData,
    fullRecords: askingResolver.fullRecords,
    countRecords: askingResolver.countRecords,

    // Generate Thread Response Breakdown
    generateThreadResponseBreakdown:
      askingResolver.generateThreadResponseBreakdown,

    // Generate Thread Response Answer
    generateThreadResponseAnswer: askingResolver.generateThreadResponseAnswer,

    // Generate Thread Response Chart
    generateThreadResponseChart: askingResolver.generateThreadResponseChart,

    // Generate Thread Response New Chart
    generateThreadResponseNewChart:
      askingResolver.generateThreadResponseNewChart,

    // Pivot Suggestion (no DB persistence; client polls pivotSuggestionResult)
    generatePivotSuggestion: askingResolver.generatePivotSuggestion,

    // Generate Thread Response Forecast
    generateThreadResponseForecast:
      askingResolver.generateThreadResponseForecast,

    // Generate Thread Response Full Report (records-based, all rows)
    generateThreadResponseFullReport:
      askingResolver.generateThreadResponseFullReport,

    // Drill Down — initial AI pivot suggestion + free-form hint refinement
    // + pure DB persistence of user-edited pivot config / drill stack.
    generateThreadResponseDrillDown:
      askingResolver.generateThreadResponseDrillDown,
    adjustThreadResponseDrillDown: askingResolver.adjustThreadResponseDrillDown,
    updateThreadResponseDrillDownConfig:
      askingResolver.updateThreadResponseDrillDownConfig,
    restoreThreadResponseDrillDown:
      askingResolver.restoreThreadResponseDrillDown,

    // Adjust Thread Response Chart
    adjustThreadResponseChart: askingResolver.adjustThreadResponseChart,

    // Adjust Thread Response New Chart
    adjustThreadResponseNewChart: askingResolver.adjustThreadResponseNewChart,

    // Views
    createView: modelResolver.createView,
    deleteView: modelResolver.deleteView,
    previewViewData: modelResolver.previewViewData,
    validateView: modelResolver.validateView,
    updateViewMetadata: modelResolver.updateViewMetadata,

    // Settings
    resetCurrentProject: projectResolver.resetCurrentProject,
    updateCurrentProject: projectResolver.updateCurrentProject,
    updateDataSource: projectResolver.updateDataSource,

    // preview
    previewSql: modelResolver.previewSql,

    // Learning
    saveLearningRecord: learningResolver.saveLearningRecord,

    // Recommendation questions
    generateThreadRecommendationQuestions:
      askingResolver.generateThreadRecommendationQuestions,
    generateProjectRecommendationQuestions:
      askingResolver.generateProjectRecommendationQuestions,
    addProjectRecommendationQuestions:
      askingResolver.addProjectRecommendationQuestions,

    // Dashboard
    updateDashboardItemLayouts: dashboardResolver.updateDashboardItemLayouts,
    createDashboardItem: dashboardResolver.createDashboardItem,
    updateDashboardItem: dashboardResolver.updateDashboardItem,
    deleteDashboardItem: dashboardResolver.deleteDashboardItem,
    previewItemSQL: dashboardResolver.previewItemSQL,
    setDashboardSchedule: dashboardResolver.setDashboardSchedule,

    // Thread Settings
    setThreadSettings: threadSettingsResolver.setThreadSettings,
    refreshThreadCache: threadSettingsResolver.refreshThreadCache,

    // SQL Pairs
    createSqlPair: sqlPairResolver.createSqlPair,
    updateSqlPair: sqlPairResolver.updateSqlPair,
    deleteSqlPair: sqlPairResolver.deleteSqlPair,
    generateQuestion: sqlPairResolver.generateQuestion,
    modelSubstitute: sqlPairResolver.modelSubstitute,
    // Instructions
    createInstruction: instructionResolver.createInstruction,
    updateInstruction: instructionResolver.updateInstruction,
    deleteInstruction: instructionResolver.deleteInstruction,

    // Report Templates
    createReportTemplate: reportTemplateResolver.createReportTemplate,
    updateReportTemplate: reportTemplateResolver.updateReportTemplate,
    deleteReportTemplate: reportTemplateResolver.deleteReportTemplate,
    duplicateReportTemplate: reportTemplateResolver.duplicateReportTemplate,

    // Saved Reports
    createSavedReport: savedReportResolver.createSavedReport,
    updateSavedReport: savedReportResolver.updateSavedReport,
    deleteSavedReport: savedReportResolver.deleteSavedReport,

    // Saved Full Reports
    createSavedFullReport: savedFullReportResolver.createSavedFullReport,
    updateSavedFullReport: savedFullReportResolver.updateSavedFullReport,
    deleteSavedFullReport: savedFullReportResolver.deleteSavedFullReport,

    // Saved Drill Downs
    createSavedDrillDown: savedDrillDownResolver.createSavedDrillDown,
    updateSavedDrillDown: savedDrillDownResolver.updateSavedDrillDown,
    deleteSavedDrillDown: savedDrillDownResolver.deleteSavedDrillDown,

    // Auth & RBAC
    signup: authResolver.signup,
    login: authResolver.login,
    logout: authResolver.logout,
    changePassword: authResolver.changePassword,
    createModelSet: modelSetResolver.createModelSet,
    renameModelSet: modelSetResolver.renameModelSet,
    deleteModelSet: modelSetResolver.deleteModelSet,
    setActiveModelSet: modelSetResolver.setActiveModelSet,
    createDataSource: dataSourceResolver.createDataSource,
    updateDataSourceCredentials: dataSourceResolver.updateDataSourceCredentials,
    deleteDataSource: dataSourceResolver.deleteDataSource,
    cleanupOrphanedDataSources: dataSourceResolver.cleanupOrphanedDataSources,
    inviteUser: userResolver.inviteUser,
    assignRole: userResolver.assignRole,
    removeRole: userResolver.removeRole,
    deleteUser: userResolver.deleteUser,

    // Model Set Snapshots (KDAPT)
    restoreModelSetFromSnapshot:
      modelSetSnapshotResolver.restoreModelSetFromSnapshot,
    deleteModelSetSnapshot: modelSetSnapshotResolver.deleteModelSetSnapshot,
    uploadModelSetSnapshot: modelSetSnapshotResolver.uploadModelSetSnapshot,
  },
  ThreadResponse: askingResolver.getThreadResponseNestedResolver(),
  DetailStep: askingResolver.getDetailStepNestedResolver(),
  ResultCandidate: askingResolver.getResultCandidateNestedResolver(),
  Thread: {
    ...threadSettingsResolver.getThreadNestedResolver(),
    canManage: (thread: { createdByUserId?: number | null }) =>
      threadAccessFor(thread.createdByUserId).canManage,
    canEdit: (thread: { createdByUserId?: number | null }) =>
      threadAccessFor(thread.createdByUserId).canEdit,
  },
  DetailedThread: {
    canManage: async (thread: { id: number }, _args: any, ctx: IContext) =>
      threadAccessFor(
        (await ctx.askingService.getThread(thread.id))?.createdByUserId,
      ).canManage,
    canEdit: async (thread: { id: number }, _args: any, ctx: IContext) =>
      threadAccessFor(
        (await ctx.askingService.getThread(thread.id))?.createdByUserId,
      ).canEdit,
  },
  SavedReport: {
    template: async (savedReport: any, _args: any, ctx: IContext) => {
      return ctx.reportTemplateService.getTemplate(savedReport.templateId);
    },
  },

  // Handle struct type to record for UI
  DiagramModelField: { type: convertColumnType },
  DiagramModelNestedField: { type: convertColumnType },
  CompactColumn: { type: convertColumnType },
  FieldInfo: { type: convertColumnType },
  DetailedColumn: { type: convertColumnType },
  DetailedNestedColumn: { type: convertColumnType },
  DetailedChangeColumn: { type: convertColumnType },

  // Add this line to include the SqlPair nested resolver
  SqlPair: sqlPairResolver.getSqlPairNestedResolver(),

  // Add ApiHistoryResponse nested resolvers
  ApiHistoryResponse: apiHistoryResolver.getApiHistoryNestedResolver(),
};

// AUTH_REQUIRED=true: every top-level Query/Mutation except the public auth
// operations requires a signed-in user, then the role permission listed in
// utils/operationPermissions.ts (plus thread ownership where it applies).
// Nested type resolvers only run under a guarded root field, so they need no
// wrapping.
const guardRootFields = (fields: Record<string, any>) => {
  for (const [name, fn] of Object.entries(fields)) {
    if (PUBLIC_OPERATIONS.has(name) || typeof fn !== 'function') continue;
    fields[name] = async (...args: any[]) => {
      requireAuthenticated(name);
      const [, operationArgs, ctx] = args as [any, any, IContext];
      await enforceOperationAccess(name, operationArgs, {
        getThread: (id) => ctx.askingService.getThread(id),
        getResponse: (id) => ctx.askingService.getResponse(id),
      });
      return fn(...args);
    };
  }
};
guardRootFields(resolvers.Query);
guardRootFields(resolvers.Mutation);

export default resolvers;
