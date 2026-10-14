import { getLogger } from '@server/utils';
import * as cronParser from 'cron-parser';
import {
  IThreadSettingsRepository,
  ThreadSettings,
} from '@server/repositories/threadSettingsRepository';
import {
  IAskingService,
  IDeployService,
  IProjectService,
  IQueryService,
} from '@server/services';

const logger = getLogger('ThreadCacheBackgroundTracker');
logger.level = 'debug';

export class ThreadCacheBackgroundTracker {
  private intervalTime: number;
  private threadSettingsRepository: IThreadSettingsRepository;
  private projectService: IProjectService;
  private deployService: IDeployService;
  private queryService: IQueryService;
  private askingService: IAskingService;
  private runningJobs = new Set<number>();

  constructor({
    threadSettingsRepository,
    projectService,
    deployService,
    queryService,
    askingService,
  }: {
    threadSettingsRepository: IThreadSettingsRepository;
    projectService: IProjectService;
    deployService: IDeployService;
    queryService: IQueryService;
    askingService: IAskingService;
  }) {
    this.threadSettingsRepository = threadSettingsRepository;
    this.projectService = projectService;
    this.deployService = deployService;
    this.queryService = queryService;
    this.askingService = askingService;
    this.intervalTime = 60000; // 1 minute
    this.start();
  }

  private start(): void {
    logger.info('Thread cache background tracker started');
    setInterval(() => {
      this.checkAndRefreshCaches();
    }, this.intervalTime);
  }

  private async checkAndRefreshCaches(): Promise<void> {
    try {
      const settings = await this.threadSettingsRepository.findAllBy({
        cacheEnabled: true,
      });

      const now = new Date();
      logger.debug(
        `Scheduler tick at ${now.toISOString()}: ${settings.length} cache-enabled threads`,
      );

      let eligible = 0;
      for (const s of settings) {
        if (!s.scheduleCron || !s.nextScheduledAt) {
          logger.debug(
            `Skip thread ${s.threadId}: missing scheduleCron or nextScheduledAt`,
          );
          continue;
        }
        const next = new Date(s.nextScheduledAt);
        if (now >= next) {
          eligible += 1;
          await this.refreshThreadCache(s);
        } else {
          logger.debug(
            `Skip thread ${s.threadId}: next at ${next.toISOString()} (> now)`,
          );
        }
      }
      logger.info(
        `Scheduler processed ${settings.length} threads; eligible=${eligible}`,
      );
    } catch (error: any) {
      logger.error(`Error checking thread caches: ${error.message}`);
    }
  }

  private async refreshThreadCache(settings: ThreadSettings): Promise<void> {
    const threadId = settings.threadId;
    if (this.runningJobs.has(threadId)) {
      logger.debug(`Thread ${threadId} refresh already in progress`);
      return;
    }
    this.runningJobs.add(threadId);

    try {
      const startedAt = Date.now();
      const responses =
        await this.askingService.getResponsesWithThread(threadId);
      if (!responses || responses.length === 0) {
        logger.debug(
          `No responses found for thread ${threadId}, skipping cache refresh`,
        );
        return;
      }
      const latest = responses.sort((a, b) => b.id - a.id)[0];
      if (!latest?.sql) {
        logger.debug(
          `Latest response has no SQL for thread ${threadId}, skipping`,
        );
        return;
      }

      const project = await this.projectService.getCurrentProject();
      const deployment = await this.deployService.getLastDeployment(project.id);
      const mdl = deployment.manifest;

      await this.queryService.preview(latest.sql, {
        project,
        manifest: mdl,
        cacheEnabled: true,
        refresh: true,
      });

      // advance next schedule
      const nextScheduledAt = this.calculateNextRunTime(settings.scheduleCron);
      await this.threadSettingsRepository.updateOne(settings.id, {
        nextScheduledAt,
      } as any);
      const tookMs = Date.now() - startedAt;
      logger.info(
        `Refreshed thread ${threadId} cache in ${tookMs}ms; next at ${nextScheduledAt?.toISOString?.() || nextScheduledAt}`,
      );
    } catch (error: any) {
      logger.error(
        `Error refreshing thread ${threadId} cache: ${error.message}`,
      );
    } finally {
      this.runningJobs.delete(threadId);
    }
  }

  private calculateNextRunTime(cronExpression: string): Date | null {
    try {
      const interval = (cronParser as any).parseExpression(cronExpression, {
        currentDate: new Date(),
      });
      return interval.next().toDate();
    } catch (error: any) {
      logger.error(`Failed to parse cron expression: ${error.message}`);
      return null;
    }
  }
}
