import { getConfig } from '@server/config';
import { bootstrapKnex } from './apollo/server/utils/knex';
import {
  ProjectRepository,
  ViewRepository,
  DeployLogRepository,
  ThreadRepository,
  ThreadResponseRepository,
  ModelRepository,
  ModelColumnRepository,
  RelationRepository,
  SchemaChangeRepository,
  ModelNestedColumnRepository,
  LearningRepository,
  DashboardItemRepository,
  DashboardRepository,
  SqlPairRepository,
  AskingTaskRepository,
  InstructionRepository,
  ApiHistoryRepository,
  DashboardItemRefreshJobRepository,
  ThreadSettingsRepository,
  ReportTemplateRepository,
  SavedReportRepository,
  SavedFullReportRepository,
  SavedDrillDownRepository,
  DataSourceRepository,
  UserRepository,
  RoleRepository,
  UserProjectRoleRepository,
} from '@server/repositories';
import {
  WrenEngineAdaptor,
  WrenAIAdaptor,
  IbisAdaptor,
  KdaptAuthAdaptor,
} from '@server/adaptors';
import {
  DataSourceMetadataService,
  QueryService,
  ProjectService,
  DeployService,
  AskingService,
  MDLService,
  DashboardService,
  AskingTaskTracker,
  InstructionService,
  ThreadSettingsService,
  AuthService,
  UserService,
  ModelSetService,
  ModelSetSnapshotService,
} from '@server/services';
import { ReportTemplateService } from '@server/services/reportTemplateService';
import { SavedReportService } from '@server/services/savedReportService';
import { SavedFullReportService } from '@server/services/savedFullReportService';
import { SavedDrillDownService } from '@server/services/savedDrillDownService';
import { PostHogTelemetry } from './apollo/server/telemetry/telemetry';
import {
  ProjectRecommendQuestionBackgroundTracker,
  ThreadRecommendQuestionBackgroundTracker,
  DashboardCacheBackgroundTracker,
  ThreadCacheBackgroundTracker,
} from './apollo/server/backgrounds';
import { SqlPairService } from './apollo/server/services/sqlPairService';

export const serverConfig = getConfig();

export const initComponents = () => {
  const telemetry = new PostHogTelemetry();
  const knex = bootstrapKnex({
    dbType: serverConfig.dbType,
    pgUrl: serverConfig.pgUrl,
    debug: serverConfig.debug,
    sqliteFile: serverConfig.sqliteFile,
  });

  // repositories
  const projectRepository = new ProjectRepository(knex);
  const deployLogRepository = new DeployLogRepository(knex);
  const threadRepository = new ThreadRepository(knex);
  const threadResponseRepository = new ThreadResponseRepository(knex);
  const viewRepository = new ViewRepository(knex);
  const modelRepository = new ModelRepository(knex);
  const modelColumnRepository = new ModelColumnRepository(knex);
  const modelNestedColumnRepository = new ModelNestedColumnRepository(knex);
  const relationRepository = new RelationRepository(knex);
  const schemaChangeRepository = new SchemaChangeRepository(knex);
  const learningRepository = new LearningRepository(knex);
  const dashboardRepository = new DashboardRepository(knex);
  const dashboardItemRepository = new DashboardItemRepository(knex);
  const sqlPairRepository = new SqlPairRepository(knex);
  const askingTaskRepository = new AskingTaskRepository(knex);
  const instructionRepository = new InstructionRepository(knex);
  const apiHistoryRepository = new ApiHistoryRepository(knex);
  const dashboardItemRefreshJobRepository =
    new DashboardItemRefreshJobRepository(knex);
  const dataSourceRepository = new DataSourceRepository(knex);
  const userRepository = new UserRepository(knex);
  const roleRepository = new RoleRepository(knex);
  const userProjectRoleRepository = new UserProjectRoleRepository(knex);

  // adaptors
  const wrenEngineAdaptor = new WrenEngineAdaptor({
    wrenEngineEndpoint: serverConfig.wrenEngineEndpoint,
  });
  const wrenAIAdaptor = new WrenAIAdaptor({
    wrenAIBaseEndpoint: serverConfig.wrenAIEndpoint,
  });
  const ibisAdaptor = new IbisAdaptor({
    ibisServerEndpoint: serverConfig.ibisServerEndpoint,
  });
  const kdaptAuthAdaptor = new KdaptAuthAdaptor({
    baseUrl:
      serverConfig.kdaptAuthEndpoint ?? 'http://kdapt-auth:8090',
  });

  // services
  const metadataService = new DataSourceMetadataService({
    ibisAdaptor,
    wrenEngineAdaptor,
  });
  const queryService = new QueryService({
    ibisAdaptor,
    wrenEngineAdaptor,
    telemetry,
  });
  const deployService = new DeployService({
    wrenAIAdaptor,
    deployLogRepository,
    telemetry,
  });
  const mdlService = new MDLService({
    projectRepository,
    modelRepository,
    modelColumnRepository,
    modelNestedColumnRepository,
    relationRepository,
    viewRepository,
  });
  const projectService = new ProjectService({
    projectRepository,
    metadataService,
    mdlService,
    wrenAIAdaptor,
    telemetry,
    dataSourceRepository,
  });
  const askingTaskTracker = new AskingTaskTracker({
    wrenAIAdaptor,
    askingTaskRepository,
    threadResponseRepository,
    viewRepository,
  });
  const askingService = new AskingService({
    telemetry,
    wrenAIAdaptor,
    deployService,
    projectService,
    viewRepository,
    threadRepository,
    threadResponseRepository,
    queryService,
    mdlService,
    askingTaskTracker,
    askingTaskRepository,
  });
  const dashboardService = new DashboardService({
    projectService,
    dashboardItemRepository,
    dashboardRepository,
  });
  const sqlPairService = new SqlPairService({
    sqlPairRepository,
    wrenAIAdaptor,
    ibisAdaptor,
  });
  const instructionService = new InstructionService({
    instructionRepository,
    wrenAIAdaptor,
  });
  const threadSettingsRepository = new ThreadSettingsRepository(knex);
  const reportTemplateRepository = new ReportTemplateRepository(knex);
  const savedReportRepository = new SavedReportRepository(knex);
  const savedFullReportRepository = new SavedFullReportRepository(knex);
  const savedDrillDownRepository = new SavedDrillDownRepository(knex);
  const threadSettingsService = new ThreadSettingsService({
    projectService,
    deployService,
    queryService,
    threadSettingsRepository,
  });

  // background trackers
  const projectRecommendQuestionBackgroundTracker =
    new ProjectRecommendQuestionBackgroundTracker({
      telemetry,
      wrenAIAdaptor,
      projectRepository,
    });
  const threadRecommendQuestionBackgroundTracker =
    new ThreadRecommendQuestionBackgroundTracker({
      telemetry,
      wrenAIAdaptor,
      threadRepository,
    });
  const dashboardCacheBackgroundTracker = new DashboardCacheBackgroundTracker({
    dashboardRepository,
    dashboardItemRepository,
    dashboardItemRefreshJobRepository,
    projectService,
    deployService,
    queryService,
  });
  const reportTemplateService = new ReportTemplateService({
    reportTemplateRepository,
  });
  const savedReportService = new SavedReportService({
    savedReportRepository,
  });
  const savedFullReportService = new SavedFullReportService({
    savedFullReportRepository,
  });
  const savedDrillDownService = new SavedDrillDownService({
    savedDrillDownRepository,
  });

  const threadCacheBackgroundTracker = new ThreadCacheBackgroundTracker({
    threadSettingsRepository,
    projectService,
    deployService,
    queryService,
    askingService,
  });

  // KDAPT auth/RBAC services
  const authService = new AuthService(kdaptAuthAdaptor, userRepository);
  const userService = new UserService(
    kdaptAuthAdaptor,
    userRepository,
    roleRepository,
    userProjectRoleRepository,
  );
  const modelSetService = new ModelSetService(
    projectRepository,
    dataSourceRepository,
    userProjectRoleRepository,
    roleRepository,
  );

  // KDAPT multi-model: snapshot service auto-exports a per-project JSON
  // dump on every successful deploy so customisations (descriptions,
  // calculated fields, relations) survive a Qdrant/wren-ui DB wipe.
  const modelSetSnapshotService = new ModelSetSnapshotService({
    projectRepository,
    modelRepository,
    modelColumnRepository,
    relationRepository,
    viewRepository,
  });
  deployService.setOnDeploySuccess(async (projectId, hash) => {
    await modelSetSnapshotService.exportSnapshot(projectId, hash);
  });

  return {
    knex,
    telemetry,

    // repositories
    projectRepository,
    deployLogRepository,
    threadRepository,
    threadResponseRepository,
    viewRepository,
    modelRepository,
    modelColumnRepository,
    relationRepository,
    schemaChangeRepository,
    learningRepository,
    modelNestedColumnRepository,
    dashboardRepository,
    dashboardItemRepository,
    sqlPairRepository,
    askingTaskRepository,
    apiHistoryRepository,
    instructionRepository,
    dashboardItemRefreshJobRepository,
    threadSettingsRepository,
    reportTemplateRepository,
    savedReportRepository,
    savedFullReportRepository,
    savedDrillDownRepository,
    dataSourceRepository,
    userRepository,
    roleRepository,
    userProjectRoleRepository,

    // adaptors
    wrenEngineAdaptor,
    wrenAIAdaptor,
    ibisAdaptor,
    kdaptAuthAdaptor,

    // services
    metadataService,
    projectService,
    queryService,
    deployService,
    askingService,
    mdlService,
    dashboardService,
    sqlPairService,
    instructionService,
    threadSettingsService,
    reportTemplateService,
    savedReportService,
    savedFullReportService,
    savedDrillDownService,
    askingTaskTracker,
    authService,
    userService,
    modelSetService,
    modelSetSnapshotService,

    // background trackers
    projectRecommendQuestionBackgroundTracker,
    threadRecommendQuestionBackgroundTracker,
    dashboardCacheBackgroundTracker,
    threadCacheBackgroundTracker,
  };
};

// singleton components
export const components = initComponents();
