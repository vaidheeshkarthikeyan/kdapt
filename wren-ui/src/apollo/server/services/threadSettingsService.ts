import { getLogger } from '@server/utils';
import * as cronParser from 'cron-parser';
import { IProjectService } from './projectService';
import { IDeployService } from './deployService';
import { IQueryService } from './queryService';
import {
  IThreadSettingsRepository,
  ThreadSettings,
} from '@server/repositories/threadSettingsRepository';
import {
  CacheScheduleDayEnum,
  ScheduleFrequencyEnum,
} from '@server/models/dashboard';
import { getUTCOffsetMinutes } from '@server/utils/timezone';

const logger = getLogger('ThreadSettingsService');
logger.level = 'debug';

export interface ThreadSchedule {
  frequency: ScheduleFrequencyEnum;
  hour?: number | null;
  minute?: number | null;
  day?: CacheScheduleDayEnum | null;
  timezone?: string | null;
  cron?: string | null;
}

export interface SetThreadSettingsInput {
  type?: string;
  pinned?: boolean;
  archived?: boolean;
  tags?: any;
  cacheEnabled?: boolean;
  schedule?: ThreadSchedule | null;
}

export interface IThreadSettingsService {
  get(threadId: number): Promise<ThreadSettings | null>;
  upsert(
    threadId: number,
    data: SetThreadSettingsInput,
  ): Promise<ThreadSettings>;
  parseCronExpression(settings: ThreadSettings): ThreadSchedule | null;
}

export class ThreadSettingsService implements IThreadSettingsService {
  private readonly projectService: IProjectService;
  private readonly deployService: IDeployService;
  private readonly queryService: IQueryService;
  private readonly threadSettingsRepository: IThreadSettingsRepository;

  constructor({
    projectService,
    deployService,
    queryService,
    threadSettingsRepository,
  }: {
    projectService: IProjectService;
    deployService: IDeployService;
    queryService: IQueryService;
    threadSettingsRepository: IThreadSettingsRepository;
  }) {
    this.projectService = projectService;
    this.deployService = deployService;
    this.queryService = queryService;
    this.threadSettingsRepository = threadSettingsRepository;
  }

  public async get(threadId: number): Promise<ThreadSettings | null> {
    return this.threadSettingsRepository.findOneBy({ threadId });
  }

  public async upsert(
    threadId: number,
    data: SetThreadSettingsInput,
  ): Promise<ThreadSettings> {
    const current = await this.threadSettingsRepository.findOneBy({ threadId });

    const toUpdate: Partial<ThreadSettings> = {};
    if (typeof data.type !== 'undefined') toUpdate.type = data.type as any;
    if (typeof data.pinned !== 'undefined') toUpdate.pinned = data.pinned;
    if (typeof data.archived !== 'undefined') toUpdate.archived = data.archived;
    if (typeof data.tags !== 'undefined') toUpdate.tags = data.tags;
    if (typeof data.cacheEnabled !== 'undefined')
      toUpdate.cacheEnabled = data.cacheEnabled;

    if (data.schedule) {
      // generate cron + next schedule
      const cronExpression = this.generateCronExpression(data.schedule);
      const nextScheduledAt = cronExpression
        ? this.calculateNextRunTime(cronExpression)
        : null;
      toUpdate.scheduleCron = cronExpression;
      toUpdate.scheduleFrequency = data.schedule.frequency;
      toUpdate.scheduleTimezone = data.schedule.timezone || null;
      toUpdate.nextScheduledAt = nextScheduledAt;
    } else if (data.schedule === null) {
      // explicitly clear schedule
      toUpdate.scheduleCron = null;
      toUpdate.scheduleFrequency = null;
      toUpdate.scheduleTimezone = null;
      toUpdate.nextScheduledAt = null;
    }

    if (!current) {
      return this.threadSettingsRepository.createOne({
        threadId,
        type: (toUpdate.type as any) || ('DEFAULT' as any),
        pinned: toUpdate.pinned ?? false,
        archived: toUpdate.archived ?? false,
        tags:
          typeof toUpdate.tags === 'undefined' ? null : (toUpdate.tags as any),
        cacheEnabled: toUpdate.cacheEnabled ?? false,
        scheduleFrequency: toUpdate.scheduleFrequency || null,
        scheduleTimezone: toUpdate.scheduleTimezone || null,
        scheduleCron: toUpdate.scheduleCron || null,
        nextScheduledAt: toUpdate.nextScheduledAt || null,
      } as any);
    }

    return this.threadSettingsRepository.updateOne(current.id, toUpdate as any);
  }

  public parseCronExpression(settings: ThreadSettings): ThreadSchedule | null {
    if (!settings.scheduleCron) return null;
    switch (settings.scheduleFrequency) {
      case ScheduleFrequencyEnum.CUSTOM:
        return {
          frequency: ScheduleFrequencyEnum.CUSTOM,
          hour: 0,
          minute: 0,
          day: null,
          timezone: settings.scheduleTimezone || '',
          cron: settings.scheduleCron,
        };
      case ScheduleFrequencyEnum.DAILY:
      case ScheduleFrequencyEnum.WEEKLY: {
        const parts = settings.scheduleCron.split(' ');
        if (parts.length !== 5) {
          throw new Error('Invalid cron expression format');
        }
        const [minute, hour, , , dayOfWeek] = parts;
        return this.toTimezone({
          frequency: settings.scheduleFrequency as ScheduleFrequencyEnum,
          hour: parseInt(hour, 10),
          minute: parseInt(minute, 10),
          day:
            settings.scheduleFrequency === ScheduleFrequencyEnum.WEEKLY
              ? (dayOfWeek as CacheScheduleDayEnum)
              : null,
          timezone: settings.scheduleTimezone || '',
          cron: null,
        });
      }
      case ScheduleFrequencyEnum.NEVER:
      default:
        return null;
    }
  }

  protected generateCronExpression(schedule: ThreadSchedule): string | null {
    const { frequency, day, hour, minute } = this.toUTC(schedule);
    switch (frequency) {
      case ScheduleFrequencyEnum.DAILY:
        return `${minute} ${hour} * * *`;
      case ScheduleFrequencyEnum.WEEKLY:
        return `${minute} ${hour} * * ${day}`;
      case ScheduleFrequencyEnum.CUSTOM:
        return schedule.cron || null;
      case ScheduleFrequencyEnum.NEVER:
      default:
        return null;
    }
  }

  protected calculateNextRunTime(cronExpression: string): Date | null {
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

  protected toUTC(schedule: ThreadSchedule): ThreadSchedule {
    if (
      !schedule.timezone ||
      schedule.frequency === ScheduleFrequencyEnum.CUSTOM
    ) {
      return schedule;
    }
    const offsetMinutes = getUTCOffsetMinutes(schedule.timezone);
    let utcMinute = (schedule.minute ?? 0) - offsetMinutes;
    let carryOver = 0;
    if (utcMinute < 0) {
      carryOver = Math.ceil(Math.abs(utcMinute) / 60);
      utcMinute = (utcMinute + carryOver * 60) % 60;
      carryOver = -carryOver;
    } else if (utcMinute >= 60) {
      carryOver = Math.floor(utcMinute / 60);
      utcMinute = utcMinute % 60;
    }
    let utcHour = (schedule.hour ?? 0) + carryOver;
    let dayAdjustment = 0;
    if (utcHour < 0) {
      dayAdjustment = Math.ceil(Math.abs(utcHour) / 24);
      utcHour = (utcHour + dayAdjustment * 24) % 24;
      dayAdjustment = -dayAdjustment;
    } else if (utcHour >= 24) {
      dayAdjustment = Math.floor(utcHour / 24);
      utcHour = utcHour % 24;
    }
    if (
      schedule.frequency === ScheduleFrequencyEnum.WEEKLY &&
      dayAdjustment !== 0
    ) {
      // shift day
      const days: CacheScheduleDayEnum[] = [
        CacheScheduleDayEnum.SUN,
        CacheScheduleDayEnum.MON,
        CacheScheduleDayEnum.TUE,
        CacheScheduleDayEnum.WED,
        CacheScheduleDayEnum.THU,
        CacheScheduleDayEnum.FRI,
        CacheScheduleDayEnum.SAT,
      ];
      const currentIndex = days.indexOf(schedule.day);
      const adjustedIndex = (currentIndex + dayAdjustment + 7) % 7;
      return {
        ...schedule,
        hour: utcHour,
        minute: utcMinute,
        day: days[adjustedIndex],
      };
    }
    return {
      ...schedule,
      hour: utcHour,
      minute: utcMinute,
    };
  }

  protected toTimezone(schedule: ThreadSchedule): ThreadSchedule {
    const { timezone } = schedule;
    if (
      [ScheduleFrequencyEnum.CUSTOM, ScheduleFrequencyEnum.NEVER].includes(
        schedule.frequency,
      ) ||
      !timezone
    ) {
      return schedule;
    }
    const offsetMinutes = getUTCOffsetMinutes(timezone);
    let localMinute = (schedule.minute ?? 0) + offsetMinutes;
    let carryOver = 0;
    if (localMinute < 0) {
      carryOver = Math.ceil(Math.abs(localMinute) / 60);
      localMinute = (localMinute + carryOver * 60) % 60;
      carryOver = -carryOver;
    } else if (localMinute >= 60) {
      carryOver = Math.floor(localMinute / 60);
      localMinute = localMinute % 60;
    }
    let localHour = (schedule.hour ?? 0) + carryOver;
    let dayAdjustment = 0;
    if (localHour < 0) {
      dayAdjustment = Math.ceil(Math.abs(localHour) / 24);
      localHour = (localHour + dayAdjustment * 24) % 24;
      dayAdjustment = -dayAdjustment;
    } else if (localHour >= 24) {
      dayAdjustment = Math.floor(localHour / 24);
      localHour = localHour % 24;
    }
    if (
      schedule.frequency === ScheduleFrequencyEnum.WEEKLY &&
      dayAdjustment !== 0
    ) {
      const days: CacheScheduleDayEnum[] = [
        CacheScheduleDayEnum.SUN,
        CacheScheduleDayEnum.MON,
        CacheScheduleDayEnum.TUE,
        CacheScheduleDayEnum.WED,
        CacheScheduleDayEnum.THU,
        CacheScheduleDayEnum.FRI,
        CacheScheduleDayEnum.SAT,
      ];
      const currentIndex = days.indexOf(schedule.day);
      const adjustedIndex = (currentIndex + dayAdjustment + 7) % 7;
      return {
        ...schedule,
        hour: localHour,
        minute: localMinute,
        day: days[adjustedIndex],
        timezone,
      };
    }
    return {
      ...schedule,
      hour: localHour,
      minute: localMinute,
      timezone,
    };
  }
}
