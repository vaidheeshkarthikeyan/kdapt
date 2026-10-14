import {
  ChartStatus,
  ForecastStatus,
  FullReportStatus,
  DrillDownStatus,
} from '@server/models/adaptor';
import { IWrenAIAdaptor } from '@server/adaptors/wrenAIAdaptor';
import {
  IThreadResponseRepository,
  ThreadResponse,
} from '@server/repositories';
import { getLogger } from '@server/utils/logger';
import {
  PostHogTelemetry,
  TelemetryEvent,
  WrenService,
} from '@server/telemetry/telemetry';

const logger = getLogger('ChartBackgroundTracker');
logger.level = 'debug';

const isFinalized = (status: ChartStatus) => {
  return (
    status === ChartStatus.FINISHED ||
    status === ChartStatus.FAILED ||
    status === ChartStatus.STOPPED
  );
};

export class ChartBackgroundTracker {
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

  private start() {
    logger.info('Chart background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          // check if same job is running
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }

          // mark the job as running
          this.runningJobs.add(threadResponse.id);
          try {
            // get the chart detail
            const chartDetail = threadResponse.chartDetail;

            // get the latest result from AI service
            const result = await this.wrenAIAdaptor.getChartResult(
              chartDetail.queryId,
            );

            // check if status change
            if (chartDetail.status === result.status) {
              logger.debug(
                `Job ${threadResponse.id} chart status not changed, finished`,
              );
              return;
            }

            // update database
            const updatedChartDetail = {
              queryId: chartDetail.queryId,
              status: result?.status,
              error: result?.error,
              description: result?.response?.reasoning,
              chartType: result?.response?.chartType?.toUpperCase() || null,
              chartSchema: result?.response?.chartSchema,
            };
            logger.debug(
              `Job ${threadResponse.id} chart status changed, updating`,
            );
            await this.threadResponseRepository.updateOne(threadResponse.id, {
              chartDetail: updatedChartDetail,
            });

            // remove the task from tracker if it is finalized
            if (isFinalized(result.status)) {
              const eventProperties = {
                question: threadResponse.question,
                error: result.error,
              };
              if (result.status === ChartStatus.FINISHED) {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_CHART,
                  eventProperties,
                );
              } else {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_CHART,
                  eventProperties,
                  WrenService.AI,
                  false,
                );
              }
              logger.debug(
                `Job ${threadResponse.id} chart is finalized, removing`,
              );
              delete this.tasks[threadResponse.id];
            }
          } finally {
            // mark the job as finished
            this.runningJobs.delete(threadResponse.id);
          }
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

export class NewChartBackgroundTracker {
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

  private start() {
    logger.info('New chart background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }

          this.runningJobs.add(threadResponse.id);
          try {
            const newChartDetail = threadResponse.newChartDetail;

            const result = await this.wrenAIAdaptor.getNewChartResult(
              newChartDetail.queryId,
            );

            if (newChartDetail.status === result.status) {
              return;
            }

            const updatedNewChartDetail = {
              queryId: newChartDetail.queryId,
              status: result?.status,
              error: result?.error,
              description: result?.response?.reasoning,
              chartType: result?.response?.chartType?.toUpperCase() || null,
              chartSchema: result?.response?.chartSchema,
            };

            await this.threadResponseRepository.updateOne(threadResponse.id, {
              newChartDetail: updatedNewChartDetail,
            });

            if (isFinalized(result.status)) {
              const eventProperties = {
                question: threadResponse.question,
                error: result.error,
              };
              if (result.status === ChartStatus.FINISHED) {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_CHART,
                  eventProperties,
                );
              } else {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_CHART,
                  eventProperties,
                  WrenService.AI,
                  false,
                );
              }
              delete this.tasks[threadResponse.id];
            }
          } finally {
            this.runningJobs.delete(threadResponse.id);
          }
        },
      );

      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(`New chart job ${index} failed: ${result.reason}`);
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

export class NewChartAdjustmentBackgroundTracker {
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

  private start() {
    logger.info('New chart adjustment background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }

          this.runningJobs.add(threadResponse.id);
          try {
            const newChartDetail = threadResponse.newChartDetail;

            const result = await this.wrenAIAdaptor.getNewChartAdjustmentResult(
              newChartDetail.queryId,
            );

            if (newChartDetail.status === result.status) {
              return;
            }

            const updatedNewChartDetail = {
              queryId: newChartDetail.queryId,
              status: result?.status,
              error: result?.error,
              description: result?.response?.reasoning,
              chartType: result?.response?.chartType?.toUpperCase() || null,
              chartSchema: result?.response?.chartSchema,
              adjustment: true,
            };

            await this.threadResponseRepository.updateOne(threadResponse.id, {
              newChartDetail: updatedNewChartDetail,
            });

            if (isFinalized(result.status)) {
              const eventProperties = {
                question: threadResponse.question,
                error: result.error,
              };
              if (result.status === ChartStatus.FINISHED) {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_ADJUST_CHART,
                  eventProperties,
                );
              } else {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_ADJUST_CHART,
                  eventProperties,
                  WrenService.AI,
                  false,
                );
              }
              delete this.tasks[threadResponse.id];
            }
          } finally {
            this.runningJobs.delete(threadResponse.id);
          }
        },
      );

      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(
              `New chart adjustment job ${index} failed: ${result.reason}`,
            );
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

export class FullReportBackgroundTracker {
  private tasks: Record<number, ThreadResponse> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private threadResponseRepository: IThreadResponseRepository;
  private runningJobs = new Set();

  constructor({
    wrenAIAdaptor,
    threadResponseRepository,
  }: {
    wrenAIAdaptor: IWrenAIAdaptor;
    threadResponseRepository: IThreadResponseRepository;
  }) {
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.threadResponseRepository = threadResponseRepository;
    this.intervalTime = 1000;
    this.start();
  }

  private start() {
    logger.info('Full report background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }
          this.runningJobs.add(threadResponse.id);
          try {
            const fullReportDetail = threadResponse.fullReportDetail;
            const result = await this.wrenAIAdaptor.getFullReportResult(
              fullReportDetail.queryId,
            );

            if (fullReportDetail.status === result.status) {
              return;
            }

            const updatedFullReportDetail = {
              ...fullReportDetail,
              status: result.status,
              error: result.error,
              rowCount: result.response?.rowCount,
              aggregatesSummary: result.response?.aggregatesSummary,
              structuredAnswer: result.response?.structuredAnswer,
              suggestedGroupings: result.response?.suggestedGroupings,
            };

            await this.threadResponseRepository.updateOne(threadResponse.id, {
              fullReportDetail: updatedFullReportDetail,
            });

            const isFinalized =
              result.status === FullReportStatus.FINISHED ||
              result.status === FullReportStatus.FAILED ||
              result.status === FullReportStatus.STOPPED;

            if (isFinalized) {
              logger.debug(
                `Full report job ${threadResponse.id} finalized (${result.status}), removing`,
              );
              delete this.tasks[threadResponse.id];
            }
          } finally {
            this.runningJobs.delete(threadResponse.id);
          }
        },
      );

      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(`Full report job ${index} failed: ${result.reason}`);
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

export class ForecastBackgroundTracker {
  private tasks: Record<number, ThreadResponse> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private threadResponseRepository: IThreadResponseRepository;
  private runningJobs = new Set();

  constructor({
    wrenAIAdaptor,
    threadResponseRepository,
  }: {
    wrenAIAdaptor: IWrenAIAdaptor;
    threadResponseRepository: IThreadResponseRepository;
  }) {
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.threadResponseRepository = threadResponseRepository;
    this.intervalTime = 1000;
    this.start();
  }

  private start() {
    logger.info('Forecast background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }
          this.runningJobs.add(threadResponse.id);
          try {
            const forecastDetail = threadResponse.forecastDetail;
            const result = await this.wrenAIAdaptor.getForecastResult(
              forecastDetail.queryId,
            );

            if (forecastDetail.status === result.status) {
              return;
            }

            const updatedForecastDetail = {
              ...forecastDetail,
              status: result.status,
              error: result.error,
              plotlyHtml: result.response?.plotlyHtml,
              results: result.response?.results,
              executionTimeMs: result.response?.executionTimeMs,
            };

            await this.threadResponseRepository.updateOne(threadResponse.id, {
              forecastDetail: updatedForecastDetail,
            });

            const isFinalized =
              result.status === ForecastStatus.FINISHED ||
              result.status === ForecastStatus.FAILED ||
              result.status === ForecastStatus.STOPPED;

            if (isFinalized) {
              logger.debug(
                `Forecast job ${threadResponse.id} finalized (${result.status}), removing`,
              );
              delete this.tasks[threadResponse.id];
            }
          } finally {
            this.runningJobs.delete(threadResponse.id);
          }
        },
      );

      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(`Forecast job ${index} failed: ${result.reason}`);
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

export class ChartAdjustmentBackgroundTracker {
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

  private start() {
    logger.info('Chart adjustment background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          // check if same job is running
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }

          // mark the job as running
          this.runningJobs.add(threadResponse.id);
          try {
            // get the chart detail
            const chartDetail = threadResponse.chartDetail;

            // get the latest result from AI service
            const result = await this.wrenAIAdaptor.getChartAdjustmentResult(
              chartDetail.queryId,
            );

            // check if status change
            if (chartDetail.status === result.status) {
              logger.debug(
                `Job ${threadResponse.id} chart status not changed, finished`,
              );
              return;
            }

            // update database
            const updatedChartDetail = {
              queryId: chartDetail.queryId,
              status: result?.status,
              error: result?.error,
              description: result?.response?.reasoning,
              chartType: result?.response?.chartType?.toUpperCase() || null,
              chartSchema: result?.response?.chartSchema,
              adjustment: true,
            };
            logger.debug(
              `Job ${threadResponse.id} chart status changed, updating`,
            );
            await this.threadResponseRepository.updateOne(threadResponse.id, {
              chartDetail: updatedChartDetail,
            });

            // remove the task from tracker if it is finalized
            if (isFinalized(result.status)) {
              const eventProperties = {
                question: threadResponse.question,
                error: result.error,
              };
              if (result.status === ChartStatus.FINISHED) {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_ADJUST_CHART,
                  eventProperties,
                );
              } else {
                this.telemetry.sendEvent(
                  TelemetryEvent.HOME_ANSWER_ADJUST_CHART,
                  eventProperties,
                  WrenService.AI,
                  false,
                );
              }
              logger.debug(
                `Job ${threadResponse.id} chart is finalized, removing`,
              );
              delete this.tasks[threadResponse.id];
            }
          } finally {
            // mark the job as finished
            this.runningJobs.delete(threadResponse.id);
          }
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

// Drill Down — polls /v1/pivot-suggestions for the initial AI pivot layout.
// On FINISHED, copies suggestedPivotConfig → pivotConfig as the seed for
// the user-editable current config. drillStack defaults to [].
export class DrillDownBackgroundTracker {
  private tasks: Record<number, ThreadResponse> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private threadResponseRepository: IThreadResponseRepository;
  private runningJobs = new Set();

  constructor({
    wrenAIAdaptor,
    threadResponseRepository,
  }: {
    wrenAIAdaptor: IWrenAIAdaptor;
    threadResponseRepository: IThreadResponseRepository;
  }) {
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.threadResponseRepository = threadResponseRepository;
    this.intervalTime = 1000;
    this.start();
  }

  private start() {
    logger.info('Drill down background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }
          this.runningJobs.add(threadResponse.id);
          try {
            const drillDownDetail = threadResponse.drillDownDetail;
            const pivotResult =
              await this.wrenAIAdaptor.getPivotSuggestionResult(
                drillDownDetail.queryId,
              );

            // Map pivot-suggestion lowercase status → DrillDownStatus uppercase.
            const upperStatus = pivotResult.status?.toUpperCase() as DrillDownStatus;

            if (drillDownDetail.status === upperStatus) {
              return;
            }

            const suggestedPivotConfig = pivotResult.response
              ? {
                  rows: pivotResult.response.rows,
                  cols: pivotResult.response.cols,
                  values: pivotResult.response.values.map((v) => ({
                    field: v.field,
                    aggregation: v.aggregation,
                  })),
                  totals: {
                    rowGrandTotals: pivotResult.response.totals.rowGrandTotals,
                    rowSubTotals: pivotResult.response.totals.rowSubTotals,
                    colGrandTotals: pivotResult.response.totals.colGrandTotals,
                    colSubTotals: pivotResult.response.totals.colSubTotals,
                  },
                }
              : undefined;

            const updatedDrillDownDetail = {
              ...drillDownDetail,
              status: upperStatus,
              error: pivotResult.error,
              reasoning: pivotResult.response?.reasoning,
              description: pivotResult.response?.description,
              suggestedPivotConfig:
                suggestedPivotConfig ?? drillDownDetail.suggestedPivotConfig,
              // Seed pivotConfig on first FINISHED; preserve any user edits
              // on subsequent updates (this tracker only fires on
              // generation, not adjustment, so first FINISHED == fresh).
              pivotConfig:
                upperStatus === DrillDownStatus.FINISHED &&
                !drillDownDetail.pivotConfig
                  ? suggestedPivotConfig
                  : drillDownDetail.pivotConfig,
              drillStack: drillDownDetail.drillStack ?? [],
            };

            await this.threadResponseRepository.updateOne(threadResponse.id, {
              drillDownDetail: updatedDrillDownDetail,
            });

            const finalized =
              upperStatus === DrillDownStatus.FINISHED ||
              upperStatus === DrillDownStatus.FAILED ||
              upperStatus === DrillDownStatus.STOPPED;

            if (finalized) {
              logger.debug(
                `Drill down job ${threadResponse.id} finalized (${upperStatus}), removing`,
              );
              delete this.tasks[threadResponse.id];
            }
          } finally {
            this.runningJobs.delete(threadResponse.id);
          }
        },
      );

      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(`Drill down job ${index} failed: ${result.reason}`);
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

// Drill Down Adjustment — polls /v1/drill-down-adjustments. On FINISHED
// overwrites drill_down_detail.pivotConfig with the refined config and
// updates reasoning/description. Leaves drillStack and
// suggestedPivotConfig untouched.
export class DrillDownAdjustmentBackgroundTracker {
  private tasks: Record<number, ThreadResponse> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private threadResponseRepository: IThreadResponseRepository;
  private runningJobs = new Set();

  constructor({
    wrenAIAdaptor,
    threadResponseRepository,
  }: {
    wrenAIAdaptor: IWrenAIAdaptor;
    threadResponseRepository: IThreadResponseRepository;
  }) {
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.threadResponseRepository = threadResponseRepository;
    this.intervalTime = 1000;
    this.start();
  }

  private start() {
    logger.info('Drill down adjustment background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map(
        (threadResponse) => async () => {
          if (this.runningJobs.has(threadResponse.id)) {
            return;
          }
          this.runningJobs.add(threadResponse.id);
          try {
            const drillDownDetail = threadResponse.drillDownDetail;
            const result =
              await this.wrenAIAdaptor.getDrillDownAdjustmentResult(
                drillDownDetail.queryId,
              );
            const upperStatus = result.status?.toUpperCase() as DrillDownStatus;

            if (drillDownDetail.status === upperStatus) {
              return;
            }

            const refinedPivotConfig = result.response
              ? {
                  rows: result.response.rows,
                  cols: result.response.cols,
                  values: result.response.values.map((v) => ({
                    field: v.field,
                    aggregation: v.aggregation,
                  })),
                  totals: {
                    rowGrandTotals: result.response.totals.rowGrandTotals,
                    rowSubTotals: result.response.totals.rowSubTotals,
                    colGrandTotals: result.response.totals.colGrandTotals,
                    colSubTotals: result.response.totals.colSubTotals,
                  },
                }
              : drillDownDetail.pivotConfig;

            const updatedDrillDownDetail = {
              ...drillDownDetail,
              status: upperStatus,
              error: result.error,
              reasoning:
                result.response?.reasoning ?? drillDownDetail.reasoning,
              description:
                result.response?.description ?? drillDownDetail.description,
              // Overwrite the current pivot only if the adjustment finished
              // cleanly with a usable layout.
              pivotConfig:
                upperStatus === DrillDownStatus.FINISHED && result.response
                  ? refinedPivotConfig
                  : drillDownDetail.pivotConfig,
            };

            await this.threadResponseRepository.updateOne(threadResponse.id, {
              drillDownDetail: updatedDrillDownDetail,
            });

            const finalized =
              upperStatus === DrillDownStatus.FINISHED ||
              upperStatus === DrillDownStatus.FAILED ||
              upperStatus === DrillDownStatus.STOPPED;

            if (finalized) {
              logger.debug(
                `Drill down adjustment job ${threadResponse.id} finalized (${upperStatus}), removing`,
              );
              delete this.tasks[threadResponse.id];
            }
          } finally {
            this.runningJobs.delete(threadResponse.id);
          }
        },
      );

      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            logger.error(
              `Drill down adjustment job ${index} failed: ${result.reason}`,
            );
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
