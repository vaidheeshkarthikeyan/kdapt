import { IProjectRepository } from '../repositories/projectRepository';
import { RecommendationQuestionStatus } from '@server/models/adaptor';
import { IWrenAIAdaptor } from '../adaptors/wrenAIAdaptor';
import { IThreadRepository, Project, Thread } from '../repositories';
import {
  ITelemetry,
  TelemetryEvent,
  WrenService,
} from '../telemetry/telemetry';
import { getLogger } from '../utils/logger';
import { Logger } from 'log4js';

// PRQ background tracker : project recommend question background tracker
const loggerPrefix = 'PRQBT:';

const isFinalized = (status: RecommendationQuestionStatus) => {
  return [
    RecommendationQuestionStatus.FINISHED,
    RecommendationQuestionStatus.FAILED,
  ].includes(status);
};

type RecommendMode = 'replace' | 'append';

interface RecommendTaskMeta {
  mode: RecommendMode;
  // For append mode: snapshot of project.questions BEFORE generation started.
  // The tracker merges new AI-generated questions into this baseline so the
  // existing batch is preserved instead of overwritten.
  baseline: any[];
}

export class ProjectRecommendQuestionBackgroundTracker {
  // tasks is a kv pair of task id and thread response
  private tasks: Record<number, Project> = {};
  // Per-task metadata so the tracker knows whether to replace or append.
  private taskMeta: Record<number, RecommendTaskMeta> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private projectRepository: IProjectRepository;
  private runningJobs = new Set();
  private telemetry: ITelemetry;
  private logger: Logger;

  constructor({
    telemetry,
    wrenAIAdaptor,
    projectRepository,
  }: {
    telemetry: ITelemetry;
    wrenAIAdaptor: IWrenAIAdaptor;
    projectRepository: IProjectRepository;
  }) {
    this.logger = getLogger('PRQ Background Tracker');
    this.logger.level = 'debug';
    this.telemetry = telemetry;
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.projectRepository = projectRepository;
    this.intervalTime = 1000;
    this.start();
  }

  public start() {
    this.logger.info('Recommend question background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map((project) => async () => {
        // check if same job is running
        if (this.runningJobs.has(this.taskKey(project))) {
          return;
        }

        // mark the job as running
        this.runningJobs.add(this.taskKey(project));

        // get the latest result from AI service

        const result =
          await this.wrenAIAdaptor.getRecommendationQuestionsResult(
            project.queryId,
          );

        // KDAPT: compute the questions array we WANT to persist, given the
        // tracker mode. In append mode we merge AI's freshly-generated
        // questions into the baseline (snapshot taken when the user clicked
        // "Add more"); in replace mode we use AI's array as-is.
        const meta: RecommendTaskMeta = this.taskMeta[
          this.taskKey(project)
        ] ?? { mode: 'replace', baseline: [] };
        const incoming = result.response?.questions || [];
        let mergedQuestions: any[];
        if (meta.mode === 'append') {
          const baselineTexts = new Set(
            meta.baseline.map((q) => q.question),
          );
          const newOnes = incoming.filter(
            (q) => !baselineTexts.has(q.question),
          );
          mergedQuestions = [...meta.baseline, ...newOnes];
        } else {
          mergedQuestions = incoming;
        }

        // check if status change
        if (
          project.questionsStatus === result.status &&
          mergedQuestions.length === (project.questions || []).length
        ) {
          // KDAPT: this fires every 1s while waiting for the AI service to
          // finish. Logging it at debug-each-time looks like a loop in
          // tail-f output. Throttle: only log once every ~10 polls.
          // (The tracker doesn't carry a poll counter directly, so we
          // sample by clock — log only on the first 5s of each 10s window.)
          const sec = Math.floor(Date.now() / 1000) % 10;
          if (sec === 0) {
            this.logger.debug(
              `${loggerPrefix}job ${this.taskKey(project)} idle (status=${result.status}, ${mergedQuestions.length} questions, polling every 1s)`,
            );
          }
          this.runningJobs.delete(this.taskKey(project));
          return;
        }

        // update database
        if (
          result.status !== project.questionsStatus ||
          mergedQuestions.length !== (project.questions || []).length
        ) {
          this.logger.debug(
            `${loggerPrefix}job ${this.taskKey(project)} (mode=${meta.mode}) have changes, persisting ${mergedQuestions.length} questions (incoming=${incoming.length}, baseline=${meta.baseline.length})`,
          );
          await this.projectRepository.updateOne(project.id, {
            questionsStatus: result.status.toUpperCase(),
            questions: mergedQuestions,
            questionsError: result.error,
          });
          project.questionsStatus = result.status;
          project.questions = mergedQuestions;
        }

        // remove the task from tracker if it is finalized
        if (isFinalized(result.status)) {
          const eventProperties = {
            projectId: project.id,
            projectType: project.type,
            status: result.status,
            questions: project.questions,
            error: result.error,
          };
          if (result.status === RecommendationQuestionStatus.FINISHED) {
            this.telemetry.sendEvent(
              TelemetryEvent.HOME_GENERATE_PROJECT_RECOMMENDATION_QUESTIONS,
              eventProperties,
            );
          } else {
            this.telemetry.sendEvent(
              TelemetryEvent.HOME_GENERATE_PROJECT_RECOMMENDATION_QUESTIONS,
              eventProperties,
              WrenService.AI,
              false,
            );
          }
          this.logger.info(
            `${loggerPrefix}FINALIZED job ${this.taskKey(project)} (mode=${meta.mode}, status=${result.status}, final question count=${(project.questions || []).length}) — removing from tracker`,
          );
          delete this.tasks[this.taskKey(project)];
          delete this.taskMeta[this.taskKey(project)];
        }

        // mark the job as finished
        this.runningJobs.delete(this.taskKey(project));
      });

      // run the jobs
      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        // show reason of rejection
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            this.logger.error(`Job ${index} failed: ${result.reason}`);
          }
        });
      });
    }, this.intervalTime);
  }

  public addTask(project: Project) {
    this.tasks[this.taskKey(project)] = project;
    // Default mode: replace (existing behavior). Caller can override via
    // addTaskAppendMode.
    this.taskMeta[this.taskKey(project)] = { mode: 'replace', baseline: [] };
  }

  // KDAPT: schedule a generation that APPENDS to the project's existing
  // questions instead of wiping them. Pass the snapshot of current
  // questions so the tracker can dedupe + merge freshly-generated ones.
  public addTaskAppendMode(project: Project, baseline: any[]) {
    this.tasks[this.taskKey(project)] = project;
    this.taskMeta[this.taskKey(project)] = {
      mode: 'append',
      baseline: baseline ?? [],
    };
    this.logger.info(
      `${loggerPrefix}STARTED append-mode generation: project.id=${project.id} queryId=${project.queryId} baseline=${baseline.length}`,
    );
  }

  public getTasks() {
    return this.tasks;
  }

  public async initialize() {
    const projects = await this.projectRepository.findAll();
    for (const project of projects) {
      if (
        this.taskKey(project) &&
        !isFinalized(project.questionsStatus as RecommendationQuestionStatus)
      ) {
        this.addTask(project);
      }
    }
  }

  public taskKey(project: Project) {
    return project.id;
  }

  public isExist(project: Project) {
    return this.tasks[this.taskKey(project)];
  }
}

export class ThreadRecommendQuestionBackgroundTracker {
  // tasks is a kv pair of task id and thread response
  private tasks: Record<number, Thread> = {};
  private intervalTime: number;
  private wrenAIAdaptor: IWrenAIAdaptor;
  private threadRepository: IThreadRepository;
  private runningJobs = new Set();
  private telemetry: ITelemetry;
  private logger: Logger;

  constructor({
    telemetry,
    wrenAIAdaptor,
    threadRepository,
  }: {
    telemetry: ITelemetry;
    wrenAIAdaptor: IWrenAIAdaptor;
    threadRepository: IThreadRepository;
  }) {
    this.logger = getLogger('TRQ Background Tracker');
    this.logger.level = 'debug';
    this.telemetry = telemetry;
    this.wrenAIAdaptor = wrenAIAdaptor;
    this.threadRepository = threadRepository;
    this.intervalTime = 1000;
    this.start();
  }

  public start() {
    this.logger.info('Recommend question background tracker started');
    setInterval(() => {
      const jobs = Object.values(this.tasks).map((thread) => async () => {
        // check if same job is running
        if (this.runningJobs.has(this.taskKey(thread))) {
          return;
        }

        // mark the job as running
        this.runningJobs.add(this.taskKey(thread));

        // get the latest result from AI service

        const result =
          await this.wrenAIAdaptor.getRecommendationQuestionsResult(
            thread.queryId,
          );

        // check if status change
        if (
          thread.questionsStatus === result.status &&
          result.response?.questions.length === (thread.questions || []).length
        ) {
          // mark the job as finished
          this.logger.debug(
            `${loggerPrefix}job ${this.taskKey(thread)} status not changed, returning question count: ${result.response?.questions.length || 0}`,
          );
          this.runningJobs.delete(this.taskKey(thread));
          return;
        }

        // update database
        if (
          result.status !== thread.questionsStatus ||
          result.response?.questions.length !== (thread.questions || []).length
        ) {
          this.logger.debug(
            `${loggerPrefix}job ${this.taskKey(thread)} have changes, returning question count: ${result.response?.questions.length || 0}, updating`,
          );
          await this.threadRepository.updateOne(thread.id, {
            questionsStatus: result.status.toUpperCase(),
            questions: result.response?.questions,
            questionsError: result.error,
          });
          thread.questionsStatus = result.status;
          thread.questions = result.response?.questions;
        }

        // remove the task from tracker if it is finalized
        if (isFinalized(result.status)) {
          const eventProperties = {
            thread_id: thread.id,
            status: result.status,
            questions: thread.questions,
            error: result.error,
          };
          if (result.status === RecommendationQuestionStatus.FINISHED) {
            this.telemetry.sendEvent(
              TelemetryEvent.HOME_GENERATE_THREAD_RECOMMENDATION_QUESTIONS,
              eventProperties,
            );
          } else {
            this.telemetry.sendEvent(
              TelemetryEvent.HOME_GENERATE_THREAD_RECOMMENDATION_QUESTIONS,
              eventProperties,
              WrenService.AI,
              false,
            );
          }
          this.logger.debug(
            `${loggerPrefix}job ${this.taskKey(thread)} is finalized, removing`,
          );
          delete this.tasks[this.taskKey(thread)];
        }

        // mark the job as finished
        this.runningJobs.delete(this.taskKey(thread));
      });

      // run the jobs
      Promise.allSettled(jobs.map((job) => job())).then((results) => {
        // show reason of rejection
        results.forEach((result, index) => {
          if (result.status === 'rejected') {
            this.logger.error(`Job ${index} failed: ${result.reason}`);
          }
        });
      });
    }, this.intervalTime);
  }

  public addTask(thread: Thread) {
    this.tasks[this.taskKey(thread)] = thread;
  }

  public getTasks() {
    return this.tasks;
  }

  public async initialize() {
    const threads = await this.threadRepository.findAll();
    for (const thread of threads) {
      if (
        !this.tasks[this.taskKey(thread)] &&
        thread.queryId &&
        !isFinalized(thread.questionsStatus as RecommendationQuestionStatus)
      ) {
        this.addTask(thread);
      }
    }
  }

  public taskKey(thread: Thread) {
    return thread.id;
  }

  public isExist(thread: Thread) {
    return this.tasks[this.taskKey(thread)];
  }
}
