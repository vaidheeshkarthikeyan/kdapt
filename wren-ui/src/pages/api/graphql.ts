import microCors from 'micro-cors';
import { NextApiRequest, NextApiResponse, PageConfig } from 'next';
import { ApolloServer } from 'apollo-server-micro';
import { typeDefs } from '@server';
import resolvers from '@server/resolvers';
import { IContext } from '@server/types';
import { GraphQLError } from 'graphql';
import { getLogger } from '@server/utils';
import { getConfig } from '@server/config';
import { ModelService } from '@server/services/modelService';
import {
  defaultApolloErrorHandler,
  GeneralErrorCodes,
} from '@/apollo/server/utils/error';
import { TelemetryEvent } from '@/apollo/server/telemetry/telemetry';
import { components } from '@/common';
import {
  buildPermissions,
  getRequestScope,
  RequestScope,
  runWithRequestScope,
} from '@/apollo/server/utils/requestScope';

const serverConfig = getConfig();
const logger = getLogger('APOLLO');
logger.level = 'debug';

const cors = microCors();

export const config: PageConfig = {
  api: {
    bodyParser: false,
  },
};

const bootstrapServer = async () => {
  const {
    telemetry,

    // repositories
    projectRepository,
    modelRepository,
    modelColumnRepository,
    relationRepository,
    deployLogRepository,
    viewRepository,
    schemaChangeRepository,
    learningRepository,
    modelNestedColumnRepository,
    dashboardRepository,
    dashboardItemRepository,
    sqlPairRepository,
    instructionRepository,
    apiHistoryRepository,
    dashboardItemRefreshJobRepository,
    threadSettingsRepository,
    reportTemplateRepository,
    reportTemplateService,
    savedReportRepository,
    savedReportService,
    savedFullReportRepository,
    savedFullReportService,
    savedDrillDownRepository,
    savedDrillDownService,
    dataSourceRepository,
    userRepository,
    roleRepository,
    userProjectRoleRepository,
    // adaptors
    wrenEngineAdaptor,
    ibisAdaptor,
    wrenAIAdaptor,
    kdaptAuthAdaptor,

    // services
    projectService,
    queryService,
    askingService,
    deployService,
    mdlService,
    dashboardService,
    sqlPairService,
    instructionService,
    threadSettingsService,
    authService,
    userService,
    modelSetService,
    modelSetSnapshotService,
    // background trackers
    projectRecommendQuestionBackgroundTracker,
    threadRecommendQuestionBackgroundTracker,
    dashboardCacheBackgroundTracker,
  } = components;

  const modelService = new ModelService({
    projectService,
    modelRepository,
    modelColumnRepository,
    relationRepository,
    viewRepository,
    mdlService,
    wrenEngineAdaptor,
    queryService,
    wrenAIAdaptor,
  });

  // initialize services
  await Promise.all([
    askingService.initialize(),
    projectRecommendQuestionBackgroundTracker.initialize(),
    threadRecommendQuestionBackgroundTracker.initialize(),
  ]);

  const apolloServer: ApolloServer = new ApolloServer({
    typeDefs,
    resolvers,
    formatError: (error: GraphQLError) => {
      // stop print error stacktrace of dry run error
      if (error.extensions?.code === GeneralErrorCodes.DRY_RUN_ERROR) {
        return defaultApolloErrorHandler(error);
      }

      // print error stacktrace of graphql error
      const stacktrace = error.extensions?.exception?.stacktrace;
      if (stacktrace) {
        logger.error(stacktrace.join('\n'));
      }

      // print original error stacktrace
      const originalError = error.extensions?.originalError as Error;
      if (originalError) {
        logger.error(`== original error ==`);
        // error may not have stack, so print error message if stack is not available
        logger.error(originalError.stack || originalError.message);
      }

      // telemetry: capture internal server error
      if (error.extensions?.code === GeneralErrorCodes.INTERNAL_SERVER_ERROR) {
        telemetry.sendEvent(
          TelemetryEvent.GRAPHQL_ERROR,
          {
            originalErrorStack: originalError?.stack,
            originalErrorMessage: originalError?.message,
            errorMessage: error.message,
          },
          error.extensions?.service,
          false,
        );
      }
      return defaultApolloErrorHandler(error);
    },
    introspection: process.env.NODE_ENV !== 'production',
    context: (): IContext => ({
      config: serverConfig,
      telemetry,
      // The per-request scope is set by the outer middleware via
      // AsyncLocalStorage. Read it here too so resolvers can grab it from
      // ctx as a fallback if ALS propagation ever breaks across an Apollo
      // boundary.
      requestScope: getRequestScope() ?? {
        user: null,
        modelSetId: null,
        roleName: null,
        permissions: buildPermissions(false, null),
      },
      // adaptor
      wrenEngineAdaptor,
      ibisServerAdaptor: ibisAdaptor,
      wrenAIAdaptor,
      kdaptAuthAdaptor,
      // services
      projectService,
      modelService,
      mdlService,
      deployService,
      askingService,
      queryService,
      dashboardService,
      sqlPairService,
      instructionService,
      threadSettingsService,
      authService,
      userService,
      modelSetService,
      modelSetSnapshotService,
      // repository
      projectRepository,
      modelRepository,
      modelColumnRepository,
      modelNestedColumnRepository,
      relationRepository,
      viewRepository,
      deployRepository: deployLogRepository,
      schemaChangeRepository,
      learningRepository,
      dashboardRepository,
      dashboardItemRepository,
      sqlPairRepository,
      instructionRepository,
      apiHistoryRepository,
      dashboardItemRefreshJobRepository,
      threadSettingsRepository,
      reportTemplateRepository,
      reportTemplateService,
      savedReportRepository,
      savedReportService,
      savedFullReportRepository,
      savedFullReportService,
      savedDrillDownRepository,
      savedDrillDownService,
      dataSourceRepository,
      userRepository,
      roleRepository,
      userProjectRoleRepository,
      // background trackers
      projectRecommendQuestionBackgroundTracker,
      threadRecommendQuestionBackgroundTracker,
      dashboardCacheBackgroundTracker,
    }),
  });
  await apolloServer.start();
  return apolloServer;
};

const startServer = bootstrapServer();

// Resolve the auth/RBAC context for this HTTP request: verify JWT (if any),
// load the local user, pick the active ModelSet (header or user's last
// active), and compute permissions. In anonymous mode (AUTH_REQUIRED=false)
// or when no token is present, scope.user is null and permissions default to
// "everything allowed" for legacy single-user installs.
const resolveRequestScope = async (
  req: NextApiRequest,
): Promise<RequestScope> => {
  const authHeader = req.headers.authorization;
  const modelSetIdHeader =
    (req.headers['x-model-set-id'] as string | undefined) ?? null;

  let user = null;
  let bearerToken: string | undefined;

  if (authHeader && /^bearer\s+/i.test(authHeader)) {
    bearerToken = authHeader.replace(/^bearer\s+/i, '').trim();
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

const handler = async (req: NextApiRequest, res: NextApiResponse) => {
  const apolloServer = await startServer;
  const scope = await resolveRequestScope(req);
  await runWithRequestScope(scope, async () => {
    await apolloServer.createHandler({
      path: '/api/graphql',
    })(req, res);
  });
};

export default cors((req: NextApiRequest, res: NextApiResponse) =>
  req.method === 'OPTIONS' ? res.status(200).end() : handler(req, res),
);
