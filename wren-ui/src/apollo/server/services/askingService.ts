import { IWrenAIAdaptor } from '@server/adaptors/wrenAIAdaptor';
import {
  AskResultStatus,
  RecommendationQuestionsResult,
  RecommendationQuestionsInput,
  RecommendationQuestion,
  WrenAIError,
  RecommendationQuestionStatus,
  ChartStatus,
  ChartAdjustmentOption,
  ForecastStatus,
  FullReportStatus,
  DrillDownStatus,
  WrenAILanguage,
  PivotSuggestionResult,
} from '@server/models/adaptor';
import { IDeployService } from './deployService';
import { IProjectService } from './projectService';
import { IThreadRepository, Thread } from '../repositories/threadRepository';
import {
  IThreadResponseRepository,
  ThreadResponse,
  ThreadResponseAdjustmentType,
} from '../repositories/threadResponseRepository';
import { getLogger } from '@server/utils';
import { isEmpty, isNil } from 'lodash';
import { safeFormatSQL } from '@server/utils/sqlFormat';
import {
  PostHogTelemetry,
  TelemetryEvent,
  WrenService,
} from '../telemetry/telemetry';
import {
  IAskingTaskRepository,
  IViewRepository,
  Project,
} from '../repositories';
import {
  IQueryService,
  PreviewDataResponse,
  DEFAULT_PREVIEW_LIMIT,
} from './queryService';
import { IMDLService } from './mdlService';
import {
  ThreadRecommendQuestionBackgroundTracker,
  ChartBackgroundTracker,
  ChartAdjustmentBackgroundTracker,
  NewChartBackgroundTracker,
  NewChartAdjustmentBackgroundTracker,
  ForecastBackgroundTracker,
  FullReportBackgroundTracker,
  DrillDownBackgroundTracker,
  DrillDownAdjustmentBackgroundTracker,
  AdjustmentBackgroundTaskTracker,
  TrackedAdjustmentResult,
} from '../backgrounds';
import { getConfig } from '@server/config';
import { getRequestScope } from '@server/utils/requestScope';
import { TextBasedAnswerBackgroundTracker } from '../backgrounds/textBasedAnswerBackgroundTracker';
import { IAskingTaskTracker, TrackedAskingResult } from './askingTaskTracker';

const config = getConfig();

const logger = getLogger('AskingService');
logger.level = 'debug';

// const QUERY_ID_PLACEHOLDER = '0';

export interface Task {
  id: string;
}

export interface AskingPayload {
  threadId?: number;
  language: string;
}

export interface AskingTaskInput {
  question: string;
}

export interface AskingDetailTaskInput {
  question?: string;
  sql?: string;
  trackedAskingResult?: TrackedAskingResult;
}

export interface AskingDetailTaskUpdateInput {
  summary?: string;
}

export enum RecommendQuestionResultStatus {
  NOT_STARTED = 'NOT_STARTED',
  GENERATING = 'GENERATING',
  FINISHED = 'FINISHED',
  FAILED = 'FAILED',
}

export interface ThreadRecommendQuestionResult {
  status: RecommendQuestionResultStatus;
  questions: RecommendationQuestion[];
  error?: WrenAIError;
}

export interface InstantRecommendedQuestionsInput {
  previousQuestions?: string[];
}

export enum ThreadResponseAnswerStatus {
  NOT_STARTED = 'NOT_STARTED',
  FETCHING_DATA = 'FETCHING_DATA',
  PREPROCESSING = 'PREPROCESSING',
  STREAMING = 'STREAMING',
  FINISHED = 'FINISHED',
  FAILED = 'FAILED',
  INTERRUPTED = 'INTERRUPTED',
}

// adjustment input
export interface AdjustmentReasoningInput {
  tables: string[];
  sqlGenerationReasoning: string;
  projectId: number;
}

export interface AdjustmentSqlInput {
  sql: string;
}

export interface IAskingService {
  /**
   * Asking task.
   */
  createAskingTask(
    input: AskingTaskInput,
    payload: AskingPayload,
    // if the asking task is rerun from a cancelled thread response
    rerunFromCancelled?: boolean,
    // if the asking task is rerun from a cancelled thread response,
    // the previous task id is the task id of the cancelled thread response
    previousTaskId?: number,
    // if the asking task is rerun from a thread response
    // the thread response id is the id of the cancelled thread response
    threadResponseId?: number,
    // KDAPT multi-model: explicit ModelSet/project id from the request scope.
    // When set, getDeployId() uses this id directly instead of relying on
    // AsyncLocalStorage propagating across the Apollo boundary.
    explicitModelSetId?: number | null,
  ): Promise<Task>;
  rerunAskingTask(
    threadResponseId: number,
    payload: AskingPayload,
  ): Promise<Task>;
  cancelAskingTask(taskId: string): Promise<void>;
  getAskingTask(taskId: string): Promise<TrackedAskingResult>;
  getAskingTaskById(id: number): Promise<TrackedAskingResult>;

  /**
   * Asking detail task.
   */
  createThread(input: AskingDetailTaskInput): Promise<Thread>;
  updateThread(
    threadId: number,
    input: Partial<AskingDetailTaskUpdateInput>,
  ): Promise<Thread>;
  deleteThread(threadId: number): Promise<void>;
  listThreads(): Promise<Thread[]>;
  getThread(threadId: number): Promise<Thread | null>;
  createThreadResponse(
    input: AskingDetailTaskInput,
    threadId: number,
  ): Promise<ThreadResponse>;
  updateThreadResponse(
    responseId: number,
    data: { sql: string },
  ): Promise<ThreadResponse>;
  getResponsesWithThread(threadId: number): Promise<ThreadResponse[]>;
  getResponse(responseId: number): Promise<ThreadResponse>;
  generateThreadResponseBreakdown(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  generateThreadResponseAnswer(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  generateThreadResponseChart(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  generateThreadResponseNewChart(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  generatePivotSuggestion(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<{ queryId: string }>;
  getPivotSuggestionResult(queryId: string): Promise<PivotSuggestionResult>;
  generateThreadResponseForecast(
    threadResponseId: number,
    input: {
      dateColumn: string;
      targetColumn: string;
      periods?: number;
      frequency?: string;
      models?: string[];
      trainSplit?: number;
      numSamples?: number;
      title?: string;
    },
  ): Promise<ThreadResponse>;
  generateThreadResponseFullReport(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  generateThreadResponseDrillDown(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  adjustThreadResponseDrillDown(
    threadResponseId: number,
    input: { hint: string; priorPivotConfig: Record<string, any> },
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  updateThreadResponseDrillDownConfig(
    threadResponseId: number,
    pivotConfig: Record<string, any>,
    drillStack?: Array<{
      dimensionKey: string;
      filterValue: string | number | null;
      label: string;
    }>,
  ): Promise<ThreadResponse>;
  restoreThreadResponseDrillDown(
    threadResponseId: number,
    pivotConfig: Record<string, any>,
    drillStack?: Array<{
      dimensionKey: string;
      filterValue: string | number | null;
      label: string;
    }>,
  ): Promise<ThreadResponse>;
  fullRecords(responseId: number): Promise<PreviewDataResponse>;
  countRecords(responseId: number): Promise<{ count: number }>;
  adjustThreadResponseChart(
    threadResponseId: number,
    input: ChartAdjustmentOption,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  adjustThreadResponseNewChart(
    threadResponseId: number,
    input: ChartAdjustmentOption,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  adjustThreadResponseWithSQL(
    threadResponseId: number,
    input: AdjustmentSqlInput,
  ): Promise<ThreadResponse>;
  adjustThreadResponseAnswer(
    threadResponseId: number,
    input: AdjustmentReasoningInput,
    configurations: { language: string },
  ): Promise<ThreadResponse>;
  cancelAdjustThreadResponseAnswer(taskId: string): Promise<void>;
  rerunAdjustThreadResponseAnswer(
    threadResponseId: number,
    projectId: number,
    configurations: { language: string },
  ): Promise<{ queryId: string }>;
  getAdjustmentTask(taskId: string): Promise<TrackedAdjustmentResult>;
  getAdjustmentTaskById(id: number): Promise<TrackedAdjustmentResult>;
  changeThreadResponseAnswerDetailStatus(
    responseId: number,
    status: ThreadResponseAnswerStatus,
    content?: string,
  ): Promise<ThreadResponse>;
  previewData(responseId: number, limit?: number): Promise<PreviewDataResponse>;
  previewBreakdownData(
    responseId: number,
    stepIndex?: number,
    limit?: number,
  ): Promise<PreviewDataResponse>;

  /**
   * Recommendation questions
   */
  createInstantRecommendedQuestions(
    input: InstantRecommendedQuestionsInput,
  ): Promise<Task>;
  getInstantRecommendedQuestions(
    queryId: string,
  ): Promise<RecommendationQuestionsResult>;
  generateThreadRecommendationQuestions(threadId: number): Promise<void>;
  getThreadRecommendationQuestions(
    threadId: number,
  ): Promise<ThreadRecommendQuestionResult>;

  deleteAllByProjectId(projectId: number): Promise<void>;
}

/**
 * utility function to check if the status is finalized
 */
const isFinalized = (status: AskResultStatus) => {
  return (
    status === AskResultStatus.FAILED ||
    status === AskResultStatus.FINISHED ||
    status === AskResultStatus.STOPPED
  );
};

/**
 * Given a list of steps, construct the SQL statement with CTEs
 * If stepIndex is provided, only construct the SQL from top to that step
 * @param steps
 * @param stepIndex
 * @returns string
 */
export const constructCteSql = (
  steps: Array<{ cteName: string; summary: string; sql: string }>,
  stepIndex?: number,
): string => {
  // validate stepIndex
  if (!isNil(stepIndex) && (stepIndex < 0 || stepIndex >= steps.length)) {
    throw new Error(`Invalid stepIndex: ${stepIndex}`);
  }

  const slicedSteps = isNil(stepIndex) ? steps : steps.slice(0, stepIndex + 1);

  // if there's only one step, return the sql directly
  if (slicedSteps.length === 1) {
    return `-- ${slicedSteps[0].summary}\n${slicedSteps[0].sql}`;
  }

  let sql = 'WITH ';
  slicedSteps.forEach((step, index) => {
    if (index === slicedSteps.length - 1) {
      // if it's the last step, remove the trailing comma.
      // no need to wrap with WITH
      sql += `\n-- ${step.summary}\n`;
      sql += `${step.sql}`;
    } else if (index === slicedSteps.length - 2) {
      // if it's the last two steps, remove the trailing comma.
      // wrap with CTE
      sql += `${step.cteName} AS`;
      sql += `\n-- ${step.summary}\n`;
      sql += `(${step.sql})`;
    } else {
      // if it's not the last step, wrap with CTE
      sql += `${step.cteName} AS`;
      sql += `\n-- ${step.summary}\n`;
      sql += `(${step.sql}),`;
    }
  });

  return sql;
};

// ── Full Report row fetch: cache + cap ────────────────────────────────────
//
// Opening the Full Report tab fires two GraphQL mutations in parallel —
// `fullRecords` (for the records table) and `generateThreadResponseFullReport`
// (for the AI pipeline). Both need the same row set. Without coordination
// they'd both hit `queryService.preview` and run the underlying SQL twice,
// which is wasteful for large result sets. This helper:
//
//   - dedupes concurrent fetches via an in-flight Promise map
//   - caches the result for CACHE_TTL_MS so re-opening the tab within the
//     window doesn't re-run the SQL either
//   - applies the MAX_FULL_REPORT_ROWS env cap, using the +1 trick to
//     detect when the underlying result set was actually larger
//
// IMPORTANT: the cache is PER-PROCESS and in-memory. It is correct only for
// a single wren-ui instance. If wren-ui is scaled to multiple replicas, each
// replica keeps its own cache, so the SQL will re-run once per replica (and
// `fullRecords`/Full Report may serve from different snapshots). For a
// horizontally-scaled deployment this would need a shared store (e.g. Redis)
// or sticky sessions. It is invalidated automatically after the TTL; restart
// the wren-ui container to flush. TTL is configurable via
// FULL_REPORT_CACHE_TTL_MS (env, milliseconds), defaulting to 10 minutes.

interface FetchedFullReportRows {
  rows: any[][];
  columns: Array<{ name: string; type: string }>;
  truncated: boolean;
  maxRows: number;
}

const FULL_REPORT_DEFAULT_CACHE_TTL_MS = 10 * 60 * 1000; // 10 minutes
const FULL_REPORT_DEFAULT_MAX_ROWS = 25_000;

function getFullReportCacheTtlMs(): number {
  const raw = process.env.FULL_REPORT_CACHE_TTL_MS;
  if (!raw) return FULL_REPORT_DEFAULT_CACHE_TTL_MS;
  const n = Number(raw);
  if (!Number.isFinite(n) || n <= 0) return FULL_REPORT_DEFAULT_CACHE_TTL_MS;
  return Math.floor(n);
}

interface CachedEntry {
  data: FetchedFullReportRows;
  expiresAt: number;
}

const fullReportRowsCache: Map<number, CachedEntry> = new Map();
const fullReportInFlight: Map<
  number,
  Promise<FetchedFullReportRows>
> = new Map();

function getMaxFullReportRows(): number {
  const raw = process.env.MAX_FULL_REPORT_ROWS;
  if (!raw) return FULL_REPORT_DEFAULT_MAX_ROWS;
  const n = Number(raw);
  if (!Number.isFinite(n) || n <= 0) return FULL_REPORT_DEFAULT_MAX_ROWS;
  return Math.floor(n);
}

async function fetchFullReportRowsOnce(
  responseId: number,
  sql: string,
  projectService: IProjectService,
  deployService: IDeployService,
  queryService: IQueryService,
): Promise<FetchedFullReportRows> {
  // Cache hit (still valid)
  const cached = fullReportRowsCache.get(responseId);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.data;
  }
  if (cached) fullReportRowsCache.delete(responseId);

  // Concurrent-call dedup — return the in-flight promise if there is one
  const inFlight = fullReportInFlight.get(responseId);
  if (inFlight) return inFlight;

  const work = (async () => {
    const project = await projectService.getCurrentProject();
    const deployment = await deployService.getLastDeployment(project.id);
    const maxRows = getMaxFullReportRows();
    // +1 trick: if the engine returns more than maxRows, we know there
    // were extras and set truncated=true. The user-visible result is
    // still capped at maxRows.
    const result = (await queryService.preview(sql, {
      project,
      manifest: deployment.manifest,
      limit: maxRows + 1,
    })) as PreviewDataResponse;

    const allRows = result.data || [];
    const truncated = allRows.length > maxRows;
    const rows = truncated ? allRows.slice(0, maxRows) : allRows;
    const columns = (result.columns || []).map((c: any) =>
      typeof c === 'string'
        ? { name: c, type: '' }
        : { name: c.name, type: c.type ?? '' },
    );

    const fetched: FetchedFullReportRows = {
      rows,
      columns,
      truncated,
      maxRows,
    };
    fullReportRowsCache.set(responseId, {
      data: fetched,
      expiresAt: Date.now() + getFullReportCacheTtlMs(),
    });
    return fetched;
  })().finally(() => {
    fullReportInFlight.delete(responseId);
  });

  fullReportInFlight.set(responseId, work);
  return work;
}

/**
 * Background tracker to track the status of the asking breakdown task
 */
class BreakdownBackgroundTracker {
  // tasks is a kv pair of task id and thread response
  private tasks: Record<number, ThreadResponse> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private threadResponseRepository: IThreadResponseRepository;
  private runningJobs = new Set();
  private telemetry: PostHogTelemetry;

  constructor({
    telemetry,
    wrenAIAdaptor,
    threadResponseRepository,
  }: {
    telemetry: PostHogTelemetry;
    wrenAIAdaptor: IWrenAIAdaptor;
    threadResponseRepository: IThreadResponseRepository;
  }) {
    this.telemetry = telemetry;
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.threadResponseRepository = threadResponseRepository;
    this.intervalTime = 1000;
    this.start();
  }

  public start() {
    logger.info('Background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          // check if same job is running
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }

          // mark the job as running
          this.runningJobs.add(threadResponse.id);

          // get the answer detail
          const breakdownDetail = threadResponse.breakdownDetail;

          // get the latest result from AI service
          const result = await this.wrenAIAdaptor.getAskDetailResult(
            breakdownDetail.queryId,
          );

          // check if status change
          if (breakdownDetail.status === result.status) {
            // mark the job as finished
            logger.debug(
              `Job ${threadResponse.id} status not changed, finished`,
            );
            this.runningJobs.delete(threadResponse.id);
            return;
          }

          // update database
          const updatedBreakdownDetail = {
            queryId: breakdownDetail.queryId,
            status: result?.status,
            error: result?.error,
            description: result?.response?.description,
            steps: result?.response?.steps,
          };
          logger.debug(`Job ${threadResponse.id} status changed, updating`);
          await this.threadResponseRepository.updateOne(threadResponse.id, {
            breakdownDetail: updatedBreakdownDetail,
          });

          // remove the task from tracker if it is finalized
          if (isFinalized(result.status)) {
            const eventProperties = {
              question: threadResponse.question,
              error: result.error,
            };
            if (result.status === AskResultStatus.FINISHED) {
              this.telemetry.sendEvent(
                TelemetryEvent.HOME_ANSWER_BREAKDOWN,
                eventProperties,
              );
            } else {
              this.telemetry.sendEvent(
                TelemetryEvent.HOME_ANSWER_BREAKDOWN,
                eventProperties,
                WrenService.AI,
                false,
              );
            }
            logger.debug(`Job ${threadResponse.id} is finalized, removing`);
            delete this.tasks[threadResponse.id];
          }

          // mark the job as finished
          this.runningJobs.delete(threadResponse.id);
        },
      );

      // run the jobs
      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        // show reason of rejection
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(`Job ${index} failed: ${result.reason}`);
          }
        });
      });
    }, this.intervalTime);
  }

  public addTask(threadResponse: ThreadResponse) {
    this.tasks[threadResponse.id] = threadResponse;
  }

  public getTasks() {
    return this.tasks;
  }
}

export class AskingService implements IAskingService {
  private wrenAIAdaptor: IWrenAIAdaptor;
  private deployService: IDeployService;
  private projectService: IProjectService;
  private viewRepository: IViewRepository;
  private threadRepository: IThreadRepository;
  private threadResponseRepository: IThreadResponseRepository;
  private breakdownBackgroundTracker: BreakdownBackgroundTracker;
  private textBasedAnswerBackgroundTracker: TextBasedAnswerBackgroundTracker;
  private chartBackgroundTracker: ChartBackgroundTracker;
  private chartAdjustmentBackgroundTracker: ChartAdjustmentBackgroundTracker;
  private newChartBackgroundTracker: NewChartBackgroundTracker;
  private newChartAdjustmentBackgroundTracker: NewChartAdjustmentBackgroundTracker;
  private forecastBackgroundTracker: ForecastBackgroundTracker;
  private fullReportBackgroundTracker: FullReportBackgroundTracker;
  private drillDownBackgroundTracker: DrillDownBackgroundTracker;
  private drillDownAdjustmentBackgroundTracker: DrillDownAdjustmentBackgroundTracker;
  private threadRecommendQuestionBackgroundTracker: ThreadRecommendQuestionBackgroundTracker;
  private queryService: IQueryService;
  private telemetry: PostHogTelemetry;
  private mdlService: IMDLService;
  private askingTaskTracker: IAskingTaskTracker;
  private askingTaskRepository: IAskingTaskRepository;
  private adjustmentBackgroundTracker: AdjustmentBackgroundTaskTracker;

  constructor({
    telemetry,
    wrenAIAdaptor,
    deployService,
    projectService,
    viewRepository,
    threadRepository,
    threadResponseRepository,
    askingTaskRepository,
    queryService,
    mdlService,
    askingTaskTracker,
  }: {
    telemetry: PostHogTelemetry;
    wrenAIAdaptor: IWrenAIAdaptor;
    deployService: IDeployService;
    projectService: IProjectService;
    viewRepository: IViewRepository;
    threadRepository: IThreadRepository;
    threadResponseRepository: IThreadResponseRepository;
    askingTaskRepository: IAskingTaskRepository;
    queryService: IQueryService;
    mdlService: IMDLService;
    askingTaskTracker: IAskingTaskTracker;
  }) {
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.deployService = deployService;
    this.projectService = projectService;
    this.viewRepository = viewRepository;
    this.threadRepository = threadRepository;
    this.threadResponseRepository = threadResponseRepository;
    this.telemetry = telemetry;
    this.queryService = queryService;
    this.breakdownBackgroundTracker = new BreakdownBackgroundTracker({
      telemetry,
      wrenAIAdaptor,
      threadResponseRepository,
    });
    this.textBasedAnswerBackgroundTracker =
      new TextBasedAnswerBackgroundTracker({
        wrenAIAdaptor,
        threadResponseRepository,
        // KDAPT multi-model: needed so the tracker resolves the correct
        // ModelSet from each thread instead of falling back to the singleton.
        threadRepository,
        projectService,
        deployService,
        queryService,
      });
    this.chartBackgroundTracker = new ChartBackgroundTracker({
      telemetry,
      wrenAIAdaptor,
      threadResponseRepository,
    });
    this.chartAdjustmentBackgroundTracker =
      new ChartAdjustmentBackgroundTracker({
        telemetry,
        wrenAIAdaptor,
        threadResponseRepository,
      });
    this.newChartBackgroundTracker = new NewChartBackgroundTracker({
      telemetry,
      wrenAIAdaptor,
      threadResponseRepository,
    });
    this.newChartAdjustmentBackgroundTracker =
      new NewChartAdjustmentBackgroundTracker({
        telemetry,
        wrenAIAdaptor,
        threadResponseRepository,
      });
    this.forecastBackgroundTracker = new ForecastBackgroundTracker({
      wrenAIAdaptor,
      threadResponseRepository,
    });
    this.fullReportBackgroundTracker = new FullReportBackgroundTracker({
      wrenAIAdaptor,
      threadResponseRepository,
    });
    this.drillDownBackgroundTracker = new DrillDownBackgroundTracker({
      wrenAIAdaptor,
      threadResponseRepository,
    });
    this.drillDownAdjustmentBackgroundTracker =
      new DrillDownAdjustmentBackgroundTracker({
        wrenAIAdaptor,
        threadResponseRepository,
      });
    this.threadRecommendQuestionBackgroundTracker =
      new ThreadRecommendQuestionBackgroundTracker({
        telemetry,
        wrenAIAdaptor,
        threadRepository,
      });
    this.adjustmentBackgroundTracker = new AdjustmentBackgroundTaskTracker({
      telemetry,
      wrenAIAdaptor,
      askingTaskRepository,
      threadResponseRepository,
    });

    this.askingTaskRepository = askingTaskRepository;
    this.mdlService = mdlService;
    this.askingTaskTracker = askingTaskTracker;
  }

  public async getThreadRecommendationQuestions(
    threadId: number,
  ): Promise<ThreadRecommendQuestionResult> {
    const thread = await this.threadRepository.findOneBy({ id: threadId });
    if (!thread) {
      throw new Error(`Thread ${threadId} not found`);
    }

    // handle not started
    const res: ThreadRecommendQuestionResult = {
      status: RecommendQuestionResultStatus.NOT_STARTED,
      questions: [],
      error: null,
    };
    if (thread.queryId && thread.questionsStatus) {
      res.status = RecommendQuestionResultStatus[thread.questionsStatus]
        ? RecommendQuestionResultStatus[thread.questionsStatus]
        : res.status;
      res.questions = thread.questions || [];
      res.error = thread.questionsError as WrenAIError;
    }
    return res;
  }

  public async generateThreadRecommendationQuestions(
    threadId: number,
  ): Promise<void> {
    const thread = await this.threadRepository.findOneBy({ id: threadId });
    if (!thread) {
      throw new Error(`Thread ${threadId} not found`);
    }

    if (this.threadRecommendQuestionBackgroundTracker.isExist(thread)) {
      logger.debug(
        `thread "${threadId}" recommended questions are generating, skip the current request`,
      );
      return;
    }

    const project = await this.projectService.getCurrentProject();
    const { manifest } = await this.mdlService.makeCurrentModelMDL();

    const threadResponses = await this.threadResponseRepository.findAllBy({
      threadId,
    });
    // descending order and get the latest 5
    const slicedThreadResponses = threadResponses
      .sort((a, b) => b.id - a.id)
      .slice(0, 5);
    const questions = slicedThreadResponses.map(({ question }) => question);
    const recommendQuestionData: RecommendationQuestionsInput = {
      manifest,
      previousQuestions: questions,
      // KDAPT multi-model: scope recommendation embeddings to this ModelSet.
      projectId: String(project.id),
      ...this.getThreadRecommendationQuestionsConfig(project),
    };

    const result = await this.wrenAIAdaptor.generateRecommendationQuestions(
      recommendQuestionData,
    );
    // reset thread recommended questions
    const updatedThread = await this.threadRepository.updateOne(threadId, {
      queryId: result.queryId,
      questionsStatus: RecommendationQuestionStatus.GENERATING,
      questions: [],
      questionsError: null,
    });
    this.threadRecommendQuestionBackgroundTracker.addTask(updatedThread);
    return;
  }

  public async initialize() {
    // list thread responses from database
    // filter status not finalized and put them into background tracker
    const threadResponses = await this.threadResponseRepository.findAll();
    const unfininshedBreakdownThreadResponses = threadResponses.filter(
      (threadResponse) =>
        threadResponse?.breakdownDetail?.status &&
        !isFinalized(
          threadResponse?.breakdownDetail?.status as AskResultStatus,
        ),
    );
    logger.info(
      `Initialization: adding unfininshed breakdown thread responses (total: ${unfininshedBreakdownThreadResponses.length}) to background tracker`,
    );
    for (const threadResponse of unfininshedBreakdownThreadResponses) {
      this.breakdownBackgroundTracker.addTask(threadResponse);
    }
  }

  /**
   * Asking task.
   */
  public async createAskingTask(
    input: AskingTaskInput,
    payload: AskingPayload,
    rerunFromCancelled?: boolean,
    previousTaskId?: number,
    threadResponseId?: number,
    explicitModelSetId?: number | null,
  ): Promise<Task> {
    const { threadId, language } = payload;
    // KDAPT multi-model: resolve project once and pass id explicitly down
    // the chain so the AI service receives `project_id` and filters Qdrant
    // retrievals to this ModelSet only.
    const project =
      await this.projectService.getCurrentProject(explicitModelSetId);
    const lastDeploy = await this.deployService.getLastDeployment(project.id);
    if (!lastDeploy) {
      throw new Error(
        `No successful deployment found for ModelSet ${project.id}. Deploy this Model first (Modeling tab → Deploy) before asking questions.`,
      );
    }
    const deployId = lastDeploy.hash;
    logger.debug(
      `createAskingTask: projectId=${project.id} deployHash=${deployId} question="${input.question}"`,
    );

    // if it's a follow-up question, then the input will have a threadId
    // then use the threadId to get the sql and get the steps of last thread response
    // construct it into AskHistory and pass to ask
    const histories = threadId
      ? await this.getAskingHistory(threadId, threadResponseId)
      : null;
    const response = await this.askingTaskTracker.createAskingTask({
      query: input.question,
      histories,
      deployId,
      projectId: project.id,
      configurations: { language },
      rerunFromCancelled,
      previousTaskId,
      threadResponseId,
    });
    return {
      id: response.queryId,
    };
  }

  public async rerunAskingTask(
    threadResponseId: number,
    payload: AskingPayload,
  ): Promise<Task> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    // get the original question and ask again
    const question = threadResponse.question;
    const input = {
      question,
    };
    const askingPayload = {
      ...payload,
      // it's possible that the threadId is not provided in the payload
      // so we'll just use the threadId from the thread response
      threadId: threadResponse.threadId,
    };
    const task = await this.createAskingTask(
      input,
      askingPayload,
      true,
      threadResponse.askingTaskId,
      threadResponseId,
    );
    return task;
  }

  public async cancelAskingTask(taskId: string): Promise<void> {
    const eventName = TelemetryEvent.HOME_CANCEL_ASK;
    try {
      await this.askingTaskTracker.cancelAskingTask(taskId);
      this.telemetry.sendEvent(eventName, {});
    } catch (err: any) {
      this.telemetry.sendEvent(eventName, {}, err.extensions?.service, false);
      throw err;
    }
  }

  public async getAskingTask(
    taskId: string,
  ): Promise<TrackedAskingResult | null> {
    return this.askingTaskTracker.getAskingResult(taskId);
  }

  public async getAskingTaskById(
    id: number,
  ): Promise<TrackedAskingResult | null> {
    return this.askingTaskTracker.getAskingResultById(id);
  }

  /**
   * Asking detail task.
   * The process of creating a thread is as follows:
   * 1. create a thread and the first thread response
   * 2. create a task on AI service to generate the detail
   * 3. update the thread response with the task id
   */
  public async createThread(input: AskingDetailTaskInput): Promise<Thread> {
    // 1. create a thread and the first thread response
    const { id } = await this.projectService.getCurrentProject();
    const thread = await this.threadRepository.createOne({
      projectId: id,
      summary: input.question,
      // Owner: only they (or an admin) may rename or delete the thread.
      createdByUserId: getRequestScope()?.user?.id ?? null,
    });

    const threadResponse = await this.threadResponseRepository.createOne({
      threadId: thread.id,
      question: input.question,
      sql: input.sql,
      askingTaskId: input.trackedAskingResult?.taskId,
    });

    // if queryId is provided, update asking task
    if (input.trackedAskingResult?.taskId) {
      await this.askingTaskTracker.bindThreadResponse(
        input.trackedAskingResult.taskId,
        input.trackedAskingResult.queryId,
        thread.id,
        threadResponse.id,
      );
    }

    // return the task id
    return thread;
  }

  public async listThreads(): Promise<Thread[]> {
    const { id } = await this.projectService.getCurrentProject();
    return await this.threadRepository.listAllTimeDescOrder(id);
  }

  public async getThread(threadId: number): Promise<Thread | null> {
    return this.threadRepository.findOneBy({ id: threadId });
  }

  public async updateThread(
    threadId: number,
    input: Partial<AskingDetailTaskUpdateInput>,
  ): Promise<Thread> {
    // if input is empty, throw error
    if (isEmpty(input)) {
      throw new Error('Update thread input is empty');
    }

    return this.threadRepository.updateOne(threadId, {
      summary: input.summary,
    });
  }

  public async deleteThread(threadId: number): Promise<void> {
    await this.threadRepository.deleteOne(threadId);
  }

  public async createThreadResponse(
    input: AskingDetailTaskInput,
    threadId: number,
  ): Promise<ThreadResponse> {
    const thread = await this.threadRepository.findOneBy({
      id: threadId,
    });

    if (!thread) {
      throw new Error(`Thread ${threadId} not found`);
    }

    const threadResponse = await this.threadResponseRepository.createOne({
      threadId: thread.id,
      question: input.question,
      sql: input.sql,
      askingTaskId: input.trackedAskingResult?.taskId,
    });

    // if queryId is provided, update asking task
    if (input.trackedAskingResult?.taskId) {
      await this.askingTaskTracker.bindThreadResponse(
        input.trackedAskingResult.taskId,
        input.trackedAskingResult.queryId,
        thread.id,
        threadResponse.id,
      );
    }

    return threadResponse;
  }

  public async updateThreadResponse(
    responseId: number,
    data: { sql: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: responseId,
    });
    if (!threadResponse) {
      throw new Error(`Thread response ${responseId} not found`);
    }

    return await this.threadResponseRepository.updateOne(responseId, {
      sql: data.sql,
    });
  }

  public async generateThreadResponseBreakdown(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const { language } = configurations;
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    // 1. create a task on AI service to generate the detail
    const projectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generateAskDetail({
      query: threadResponse.question,
      sql: threadResponse.sql,
      projectId,
      configurations: { language },
    });

    // 2. update the thread response with breakdown detail
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        breakdownDetail: {
          queryId: response.queryId,
          status: AskResultStatus.UNDERSTANDING,
        },
      },
    );

    // 3. put the task into background tracker
    this.breakdownBackgroundTracker.addTask(updatedThreadResponse);

    // return the task id
    return updatedThreadResponse;
  }

  public async generateThreadResponseAnswer(
    threadResponseId: number,
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    // update with initial status
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        answerDetail: {
          status: ThreadResponseAnswerStatus.NOT_STARTED,
        },
      },
    );

    // put the task into background tracker
    this.textBasedAnswerBackgroundTracker.addTask(updatedThreadResponse);

    return updatedThreadResponse;
  }

  public async generateThreadResponseChart(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    // 1. create a task on AI service to generate the chart
    const chartProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generateChart({
      query: threadResponse.question,
      sql: threadResponse.sql,
      projectId: String(chartProjectId),
      configurations,
    });

    // 2. update the thread response with chart detail
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        chartDetail: {
          queryId: response.queryId,
          status: ChartStatus.FETCHING,
        },
      },
    );

    // 3. put the task into background tracker
    this.chartBackgroundTracker.addTask(updatedThreadResponse);

    return updatedThreadResponse;
  }

  public async adjustThreadResponseChart(
    threadResponseId: number,
    input: ChartAdjustmentOption,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    // 1. create a task on AI service to adjust the chart
    const adjustChartProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.adjustChart({
      query: threadResponse.question,
      sql: threadResponse.sql,
      adjustmentOption: input,
      chartSchema: threadResponse.chartDetail?.chartSchema,
      projectId: String(adjustChartProjectId),
      configurations,
    });

    // 2. update the thread response with chart detail
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        chartDetail: {
          queryId: response.queryId,
          status: ChartStatus.FETCHING,
          adjustment: true,
        },
      },
    );

    // 3. put the task into background tracker
    this.chartAdjustmentBackgroundTracker.addTask(updatedThreadResponse);

    return updatedThreadResponse;
  }

  public async generateThreadResponseNewChart(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const newChartProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generateNewChart({
      query: threadResponse.question,
      sql: threadResponse.sql,
      projectId: String(newChartProjectId),
      configurations,
    });

    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        newChartDetail: {
          queryId: response.queryId,
          status: ChartStatus.FETCHING,
        },
      },
    );

    this.newChartBackgroundTracker.addTask(updatedThreadResponse);
    return updatedThreadResponse;
  }

  // ── Pivot suggestion (no DB persistence; queryId returned to client) ──
  public async generatePivotSuggestion(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<{ queryId: string }> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });
    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }
    const pivotProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generatePivotSuggestion({
      query: threadResponse.question,
      sql: threadResponse.sql,
      projectId: String(pivotProjectId),
      configurations,
    });
    return { queryId: response.queryId };
  }

  public async getPivotSuggestionResult(
    queryId: string,
  ): Promise<PivotSuggestionResult> {
    return this.wrenAIAdaptor.getPivotSuggestionResult(queryId);
  }

  public async generateThreadResponseForecast(
    threadResponseId: number,
    input: {
      dateColumn: string;
      targetColumn: string;
      periods?: number;
      frequency?: string;
      models?: string[];
      trainSplit?: number;
      numSamples?: number;
      title?: string;
    },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const forecastProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generateForecast({
      sql: threadResponse.sql,
      dateColumn: input.dateColumn,
      targetColumn: input.targetColumn,
      periods: input.periods,
      frequency: input.frequency,
      models: input.models,
      trainSplit: input.trainSplit,
      numSamples: input.numSamples,
      title: input.title || threadResponse.question,
      projectId: String(forecastProjectId),
    });

    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        forecastDetail: {
          queryId: response.queryId,
          status: ForecastStatus.FETCHING,
          input: {
            sql: threadResponse.sql,
            dateColumn: input.dateColumn,
            targetColumn: input.targetColumn,
            periods: input.periods,
            frequency: input.frequency,
            models: input.models,
            trainSplit: input.trainSplit,
          },
        },
      },
    );

    this.forecastBackgroundTracker.addTask(updatedThreadResponse);
    return updatedThreadResponse;
  }

  // Full Report — pandas-aggregated structured answer over all rows
  // (capped at MAX_FULL_REPORT_ROWS). Fetches the rows once via
  // `fetchFullReportRowsOnce`; both this mutation and the sibling
  // `fullRecords` mutation share that single fetch via an in-memory TTL
  // cache, so opening the Full Report tab hits the SQL engine ONCE per
  // thread response, not twice.
  public async generateThreadResponseFullReport(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }
    if (!threadResponse.sql) {
      throw new Error(
        `Thread response ${threadResponseId} has no SQL — cannot build a full report`,
      );
    }

    const fetched = await fetchFullReportRowsOnce(
      threadResponseId,
      threadResponse.sql,
      this.projectService,
      this.deployService,
      this.queryService,
    );

    // Kick off the AI pipeline with the fetched rows.
    const fullReportProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generateFullReport({
      query: threadResponse.question,
      sql: threadResponse.sql,
      rows: fetched.rows,
      columns: fetched.columns,
      projectId: String(fullReportProjectId),
      configurations,
    });

    // Persist the queued state. Carry rowCount + truncated forward so the
    // UI can show "computing report over N rows…" plus a truncation
    // warning before the LLM finishes.
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        fullReportDetail: {
          queryId: response.queryId,
          status: FullReportStatus.FETCHING,
          rowCount: fetched.rows.length,
          truncated: fetched.truncated,
        },
      },
    );

    this.fullReportBackgroundTracker.addTask(updatedThreadResponse);
    return updatedThreadResponse;
  }

  // Drill Down — kicks off the AI pivot suggestion (reuses
  // /v1/pivot-suggestions). The AI service runs the SQL itself; the UI
  // fetches the row data separately via fullRecords for client-side
  // pivot rendering and drill-stack filtering.
  public async generateThreadResponseDrillDown(
    threadResponseId: number,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }
    if (!threadResponse.sql) {
      throw new Error(
        `Thread response ${threadResponseId} has no SQL — cannot drill down`,
      );
    }

    const projectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.generatePivotSuggestion({
      query: threadResponse.question,
      sql: threadResponse.sql,
      projectId: String(projectId),
      configurations,
    });

    // Wipe any prior drill state (pivotConfig/drillStack) when the user
    // re-triggers — the AI is re-suggesting from scratch.
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        drillDownDetail: {
          queryId: response.queryId,
          status: DrillDownStatus.FETCHING,
        },
      },
    );

    this.drillDownBackgroundTracker.addTask(updatedThreadResponse);
    return updatedThreadResponse;
  }

  public async adjustThreadResponseDrillDown(
    threadResponseId: number,
    input: { hint: string; priorPivotConfig: Record<string, any> },
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }
    if (!threadResponse.sql) {
      throw new Error(
        `Thread response ${threadResponseId} has no SQL — cannot adjust drill-down`,
      );
    }

    const projectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    // The AI service re-runs the SQL internally (data field omitted) so we
    // don't have to ship rows over the wire just for column-type context.
    const response = await this.wrenAIAdaptor.adjustDrillDown({
      query: threadResponse.question,
      sql: threadResponse.sql,
      priorPivotConfig: input.priorPivotConfig,
      hint: input.hint,
      projectId: String(projectId),
      configurations,
    });

    const priorDetail = threadResponse.drillDownDetail || ({} as any);
    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        drillDownDetail: {
          ...priorDetail,
          queryId: response.queryId,
          status: DrillDownStatus.FETCHING,
        },
      },
    );

    this.drillDownAdjustmentBackgroundTracker.addTask(updatedThreadResponse);
    return updatedThreadResponse;
  }

  // Pure DB write: persist user edits to pivot config / drill stack with
  // no AI call. Used for config-panel edits, drill-into-row clicks, and
  // breadcrumb pops so refresh-survives the user's exploration.
  public async updateThreadResponseDrillDownConfig(
    threadResponseId: number,
    pivotConfig: Record<string, any>,
    drillStack?: Array<{
      dimensionKey: string;
      filterValue: string | number | null;
      label: string;
    }>,
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });
    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const priorDetail = threadResponse.drillDownDetail || ({} as any);
    return this.threadResponseRepository.updateOne(threadResponse.id, {
      drillDownDetail: {
        ...priorDetail,
        pivotConfig,
        drillStack: drillStack ?? priorDetail.drillStack ?? [],
      },
    });
  }

  // Pure DB write: seed a FINISHED drill_down_detail directly from a SAVED
  // drill-down's pivotConfig/drillStack — NO AI call. Opening a saved
  // drill-down previously re-ran the LLM pivot-suggestion pipeline only to
  // overwrite its output with the saved config; this restores the saved
  // view immediately. Rows still come from the cached fullRecords fetch.
  public async restoreThreadResponseDrillDown(
    threadResponseId: number,
    pivotConfig: Record<string, any>,
    drillStack?: Array<{
      dimensionKey: string;
      filterValue: string | number | null;
      label: string;
    }>,
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });
    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const priorDetail = threadResponse.drillDownDetail || ({} as any);
    return this.threadResponseRepository.updateOne(threadResponse.id, {
      drillDownDetail: {
        ...priorDetail,
        status: DrillDownStatus.FINISHED,
        error: null,
        // Seed both the suggested and the active config from the saved
        // layout so DrillDownView renders identically to a fresh generation.
        suggestedPivotConfig: pivotConfig,
        pivotConfig,
        drillStack: drillStack ?? [],
        reasoning: 'Restored from saved drill-down.',
      },
    });
  }

  // Cheap pre-flight count for the progress-bar UX: wrap the response's
  // SQL in COUNT(*) and return the bound. This is fired in parallel with
  // the actual record fetch so the UI can show "X / N" while data streams
  // back from ibis. Cost = one extra DB round-trip; usually fast on
  // indexed tables, can be slow on huge full-table scans (in which case
  // the full fetch wouldn't be cheap either).
  public async countRecords(responseId: number): Promise<{ count: number }> {
    const response = await this.getResponse(responseId);
    if (!response) {
      throw new Error(`Thread response ${responseId} not found`);
    }
    if (!response.sql) {
      throw new Error(`Thread response ${responseId} has no SQL`);
    }
    const project = await this.projectService.getCurrentProject();
    const deployment = await this.deployService.getLastDeployment(project.id);
    // Strip a trailing semicolon if present — wrapping a SQL that ends
    // with `;` produces a syntax error on most engines.
    const innerSql = response.sql.trim().replace(/;\s*$/, '');
    const countSql = `SELECT COUNT(*) AS cnt FROM (${innerSql}) sub_count_query`;
    const result = (await this.queryService.preview(countSql, {
      project,
      manifest: deployment.manifest,
      limit: 1,
    })) as PreviewDataResponse;
    const row = result?.data?.[0];
    const cnt = Array.isArray(row) ? Number(row[0]) : Number(row);
    return { count: Number.isFinite(cnt) ? cnt : 0 };
  }

  public async fullRecords(responseId: number): Promise<{
    columns: any[];
    data: any[][];
    truncated: boolean;
    maxRows: number;
  }> {
    const response = await this.getResponse(responseId);
    if (!response) {
      throw new Error(`Thread response ${responseId} not found`);
    }
    if (!response.sql) {
      throw new Error(`Thread response ${responseId} has no SQL`);
    }
    const fetched = await fetchFullReportRowsOnce(
      responseId,
      response.sql,
      this.projectService,
      this.deployService,
      this.queryService,
    );
    return {
      columns: fetched.columns,
      data: fetched.rows,
      truncated: fetched.truncated,
      maxRows: fetched.maxRows,
    };
  }

  public async adjustThreadResponseNewChart(
    threadResponseId: number,
    input: ChartAdjustmentOption,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });

    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const adjustNewChartProjectId = await this.getProjectIdForThreadResponse(
      threadResponse.id,
    );
    const response = await this.wrenAIAdaptor.adjustNewChart({
      query: threadResponse.question,
      sql: threadResponse.sql,
      adjustmentOption: input,
      chartSchema: threadResponse.newChartDetail?.chartSchema,
      projectId: String(adjustNewChartProjectId),
      configurations,
    });

    const updatedThreadResponse = await this.threadResponseRepository.updateOne(
      threadResponse.id,
      {
        newChartDetail: {
          queryId: response.queryId,
          status: ChartStatus.FETCHING,
          adjustment: true,
        },
      },
    );

    this.newChartAdjustmentBackgroundTracker.addTask(updatedThreadResponse);
    return updatedThreadResponse;
  }

  public async getResponsesWithThread(threadId: number) {
    return this.threadResponseRepository.getResponsesWithThread(threadId);
  }

  public async getResponse(responseId: number) {
    return this.threadResponseRepository.findOneBy({ id: responseId });
  }

  public async previewData(responseId: number, limit?: number) {
    const response = await this.getResponse(responseId);
    if (!response) {
      throw new Error(`Thread response ${responseId} not found`);
    }
    const project = await this.projectService.getCurrentProject();
    const deployment = await this.deployService.getLastDeployment(project.id);
    const mdl = deployment.manifest;
    const eventName = TelemetryEvent.HOME_PREVIEW_ANSWER;
    try {
      const data = (await this.queryService.preview(response.sql, {
        project,
        // Default to the same limit the LLM-generation read used so this
        // on-demand preview shares the ibis-server query cache instead of
        // re-executing the same 500-row query against the source.
        manifest: mdl,
        limit: limit ?? DEFAULT_PREVIEW_LIMIT,
        cacheEnabled: true,
      })) as PreviewDataResponse;
      this.telemetry.sendEvent(eventName, { sql: response.sql });
      return data;
    } catch (err: any) {
      this.telemetry.sendEvent(
        eventName,
        { sql: response.sql, error: err.message },
        err.extensions?.service,
        false,
      );
      throw err;
    }
  }

  /**
   * this function is used to preview the data of a thread response
   * get the target thread response and get the steps
   * construct the CTEs and get the data
   * @param responseId: the id of the thread response
   * @param stepIndex: the step in the response detail
   * @returns Promise<QueryResponse>
   */
  public async previewBreakdownData(
    responseId: number,
    stepIndex?: number,
    limit?: number,
  ): Promise<PreviewDataResponse> {
    const response = await this.getResponse(responseId);
    if (!response) {
      throw new Error(`Thread response ${responseId} not found`);
    }
    const project = await this.projectService.getCurrentProject();
    const deployment = await this.deployService.getLastDeployment(project.id);
    const mdl = deployment.manifest;
    const steps = response?.breakdownDetail?.steps;
    const sql = safeFormatSQL(constructCteSql(steps, stepIndex));
    const eventName = TelemetryEvent.HOME_PREVIEW_ANSWER;
    try {
      const data = (await this.queryService.preview(sql, {
        project,
        manifest: mdl,
        limit,
      })) as PreviewDataResponse;
      this.telemetry.sendEvent(eventName, { sql });
      return data;
    } catch (err: any) {
      this.telemetry.sendEvent(
        eventName,
        { sql, error: err.message },
        err.extensions?.service,
        false,
      );
      throw err;
    }
  }

  public async createInstantRecommendedQuestions(
    input: InstantRecommendedQuestionsInput,
  ): Promise<Task> {
    const project = await this.projectService.getCurrentProject();
    const { manifest } = await this.deployService.getLastDeployment(project.id);

    const response = await this.wrenAIAdaptor.generateRecommendationQuestions({
      manifest,
      previousQuestions: input.previousQuestions,
      // KDAPT multi-model: scope recommendation embeddings to this ModelSet.
      projectId: String(project.id),
      ...this.getThreadRecommendationQuestionsConfig(project),
    });
    return { id: response.queryId };
  }

  public async getInstantRecommendedQuestions(
    queryId: string,
  ): Promise<RecommendationQuestionsResult> {
    const response =
      await this.wrenAIAdaptor.getRecommendationQuestionsResult(queryId);
    return response;
  }

  public async deleteAllByProjectId(projectId: number): Promise<void> {
    // delete all threads
    await this.threadRepository.deleteAllBy({ projectId });
  }

  public async changeThreadResponseAnswerDetailStatus(
    responseId: number,
    status: ThreadResponseAnswerStatus,
    content?: string,
  ): Promise<ThreadResponse> {
    const response = await this.threadResponseRepository.findOneBy({
      id: responseId,
    });
    if (!response) {
      throw new Error(`Thread response ${responseId} not found`);
    }

    if (response.answerDetail?.status === status) {
      return;
    }

    const updatedResponse = await this.threadResponseRepository.updateOne(
      responseId,
      {
        answerDetail: {
          ...response.answerDetail,
          status,
          content,
        },
      },
    );

    return updatedResponse;
  }

  private async getDeployId(explicitModelSetId?: number | null) {
    const { id } =
      await this.projectService.getCurrentProject(explicitModelSetId);
    const lastDeploy = await this.deployService.getLastDeployment(id);
    if (!lastDeploy) {
      throw new Error(
        `No successful deployment found for ModelSet ${id}. Deploy this Model first (Modeling tab → Deploy) before asking questions.`,
      );
    }
    return lastDeploy.hash;
  }

  // KDAPT multi-model: resolve the ModelSet (project) id that owns a given
  // thread response. Every downstream AI-service call that operates on a
  // saved response must pass this id so the AI service filters Qdrant by
  // the right project_id.
  private async getProjectIdForThreadResponse(
    threadResponseId: number,
  ): Promise<number> {
    const tr = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });
    if (!tr) throw new Error(`Thread response ${threadResponseId} not found`);
    const thread = await this.threadRepository.findOneBy({ id: tr.threadId });
    if (!thread)
      throw new Error(`Thread ${tr.threadId} not found for response ${tr.id}`);
    return thread.projectId;
  }

  public async adjustThreadResponseWithSQL(
    threadResponseId: number,
    input: AdjustmentSqlInput,
  ): Promise<ThreadResponse> {
    const response = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });
    if (!response) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    return await this.threadResponseRepository.createOne({
      sql: input.sql,
      threadId: response.threadId,
      question: response.question,
      adjustment: {
        type: ThreadResponseAdjustmentType.APPLY_SQL,
        payload: {
          originalThreadResponseId: response.id,
          sql: input.sql,
        },
      },
    });
  }

  public async adjustThreadResponseAnswer(
    threadResponseId: number,
    input: AdjustmentReasoningInput,
    configurations: { language: string },
  ): Promise<ThreadResponse> {
    const originalThreadResponse =
      await this.threadResponseRepository.findOneBy({
        id: threadResponseId,
      });
    if (!originalThreadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const { createdThreadResponse } =
      await this.adjustmentBackgroundTracker.createAdjustmentTask({
        threadId: originalThreadResponse.threadId,
        tables: input.tables,
        sqlGenerationReasoning: input.sqlGenerationReasoning,
        sql: originalThreadResponse.sql,
        projectId: input.projectId,
        configurations,
        question: originalThreadResponse.question,
        originalThreadResponseId: originalThreadResponse.id,
      });
    return createdThreadResponse;
  }

  public async cancelAdjustThreadResponseAnswer(taskId: string): Promise<void> {
    // call cancelAskFeedback on AI service
    await this.adjustmentBackgroundTracker.cancelAdjustmentTask(taskId);
  }

  public async rerunAdjustThreadResponseAnswer(
    threadResponseId: number,
    projectId: number,
    configurations: { language: string },
  ): Promise<{ queryId: string }> {
    const threadResponse = await this.threadResponseRepository.findOneBy({
      id: threadResponseId,
    });
    if (!threadResponse) {
      throw new Error(`Thread response ${threadResponseId} not found`);
    }

    const { queryId } =
      await this.adjustmentBackgroundTracker.rerunAdjustmentTask({
        threadId: threadResponse.threadId,
        threadResponseId,
        projectId,
        configurations,
      });
    return { queryId };
  }

  public async getAdjustmentTask(
    taskId: string,
  ): Promise<TrackedAdjustmentResult | null> {
    return this.adjustmentBackgroundTracker.getAdjustmentResult(taskId);
  }

  public async getAdjustmentTaskById(
    id: number,
  ): Promise<TrackedAdjustmentResult | null> {
    return this.adjustmentBackgroundTracker.getAdjustmentResultById(id);
  }

  /**
   * Get the thread response of a thread for asking
   * @param threadId
   * @returns Promise<ThreadResponse[]>
   */
  private async getAskingHistory(
    threadId: number,
    excludeThreadResponseId?: number,
  ): Promise<ThreadResponse[]> {
    if (!threadId) {
      return [];
    }
    let responses = await this.threadResponseRepository.getResponsesWithThread(
      threadId,
      10,
    );

    // exclude the thread response if the excludeThreadResponseId is provided
    // it's used when rerun the asking task, we don't want include the cancelled thread response
    if (excludeThreadResponseId) {
      responses = responses.filter(
        (response) => response.id !== excludeThreadResponseId,
      );
    }

    // filter out the thread response with empty sql
    return responses.filter((response) => response.sql);
  }

  private getThreadRecommendationQuestionsConfig(project: Project) {
    return {
      maxCategories: config.threadRecommendationQuestionMaxCategories,
      maxQuestions: config.threadRecommendationQuestionsMaxQuestions,
      configuration: {
        language: WrenAILanguage[project.language] || WrenAILanguage.EN,
      },
    };
  }
}
