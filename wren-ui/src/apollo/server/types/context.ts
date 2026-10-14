import { IConfig } from '@server/config';
import {
  IIbisAdaptor,
  IWrenAIAdaptor,
  IWrenEngineAdaptor,
  IKdaptAuthAdaptor,
} from '@server/adaptors';
import { RequestScope } from '@server/utils/requestScope';
import {
  IModelColumnRepository,
  IModelNestedColumnRepository,
  IModelRepository,
  IProjectRepository,
  IRelationRepository,
  IViewRepository,
  ILearningRepository,
  ISchemaChangeRepository,
  IDeployLogRepository,
  IDashboardRepository,
  IDashboardItemRepository,
  ISqlPairRepository,
  IInstructionRepository,
  IApiHistoryRepository,
  IDashboardItemRefreshJobRepository,
  IThreadSettingsRepository,
  IReportTemplateRepository,
  ISavedReportRepository,
  ISavedFullReportRepository,
  ISavedDrillDownRepository,
  IDataSourceRepository,
  IUserRepository,
  IRoleRepository,
  IUserProjectRoleRepository,
} from '@server/repositories';
import {
  IQueryService,
  IAskingService,
  IDeployService,
  IModelService,
  IMDLService,
  IProjectService,
  IDashboardService,
  IInstructionService,
  IThreadSettingsService,
  IAuthService,
  IUserService,
  IModelSetService,
  IModelSetSnapshotService,
} from '@server/services';
import { IReportTemplateService } from '@server/services/reportTemplateService';
import { ISavedReportService } from '@server/services/savedReportService';
import { ISavedFullReportService } from '@server/services/savedFullReportService';
import { ISavedDrillDownService } from '@server/services/savedDrillDownService';
import { ITelemetry } from '@server/telemetry/telemetry';
import {
  ProjectRecommendQuestionBackgroundTracker,
  ThreadRecommendQuestionBackgroundTracker,
  DashboardCacheBackgroundTracker,
} from '@server/backgrounds';
import { ISqlPairService } from '../services/sqlPairService';

export interface IContext {
  config: IConfig;
  // telemetry
  telemetry: ITelemetry;
  // KDAPT multi-model: explicit copy of the per-request scope (user, active
  // ModelSet, role). Same data that AsyncLocalStorage carries via
  // getRequestScope(), exposed here as a belt-and-suspenders for resolvers
  // that prefer ctx-passing over implicit ALS lookup.
  requestScope: RequestScope;

  // adaptor
  wrenEngineAdaptor: IWrenEngineAdaptor;
  ibisServerAdaptor: IIbisAdaptor;
  wrenAIAdaptor: IWrenAIAdaptor;
  kdaptAuthAdaptor: IKdaptAuthAdaptor;

  // services
  projectService: IProjectService;
  modelService: IModelService;
  mdlService: IMDLService;
  deployService: IDeployService;
  askingService: IAskingService;
  queryService: IQueryService;
  dashboardService: IDashboardService;
  sqlPairService: ISqlPairService;
  instructionService: IInstructionService;
  threadSettingsService: IThreadSettingsService;
  reportTemplateService: IReportTemplateService;
  savedReportService: ISavedReportService;
  savedFullReportService: ISavedFullReportService;
  savedDrillDownService: ISavedDrillDownService;
  authService: IAuthService;
  userService: IUserService;
  modelSetService: IModelSetService;
  modelSetSnapshotService: IModelSetSnapshotService;

  // repository
  projectRepository: IProjectRepository;
  modelRepository: IModelRepository;
  modelColumnRepository: IModelColumnRepository;
  modelNestedColumnRepository: IModelNestedColumnRepository;
  relationRepository: IRelationRepository;
  viewRepository: IViewRepository;
  deployRepository: IDeployLogRepository;
  schemaChangeRepository: ISchemaChangeRepository;
  learningRepository: ILearningRepository;
  dashboardRepository: IDashboardRepository;
  dashboardItemRepository: IDashboardItemRepository;
  sqlPairRepository: ISqlPairRepository;
  instructionRepository: IInstructionRepository;
  apiHistoryRepository: IApiHistoryRepository;
  dashboardItemRefreshJobRepository: IDashboardItemRefreshJobRepository;
  threadSettingsRepository: IThreadSettingsRepository;
  reportTemplateRepository: IReportTemplateRepository;
  savedReportRepository: ISavedReportRepository;
  savedFullReportRepository: ISavedFullReportRepository;
  savedDrillDownRepository: ISavedDrillDownRepository;
  dataSourceRepository: IDataSourceRepository;
  userRepository: IUserRepository;
  roleRepository: IRoleRepository;
  userProjectRoleRepository: IUserProjectRoleRepository;

  // background trackers
  projectRecommendQuestionBackgroundTracker: ProjectRecommendQuestionBackgroundTracker;
  threadRecommendQuestionBackgroundTracker: ThreadRecommendQuestionBackgroundTracker;
  dashboardCacheBackgroundTracker: DashboardCacheBackgroundTracker;
}
