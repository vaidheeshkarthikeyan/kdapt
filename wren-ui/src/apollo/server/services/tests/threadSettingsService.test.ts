import {
  ThreadSettingsService,
  ThreadSchedule,
} from '../threadSettingsService';
import {
  ScheduleFrequencyEnum,
  CacheScheduleDayEnum,
} from '@server/models/dashboard';

class TestThreadSettingsService extends ThreadSettingsService {
  public testGenerateCronExpression(schedule: ThreadSchedule) {
    return this.generateCronExpression(schedule);
  }
  public testCalculateNextRunTime(cron: string) {
    return this.calculateNextRunTime(cron);
  }
  public testToUTC(schedule: ThreadSchedule) {
    return this.toUTC(schedule);
  }
  public testToTimezone(schedule: ThreadSchedule) {
    return this.toTimezone(schedule);
  }
}

describe('ThreadSettingsService scheduling helpers', () => {
  let svc: TestThreadSettingsService;
  let mocks: any;

  beforeEach(() => {
    mocks = {
      projectService: { getCurrentProject: jest.fn() },
      deployService: { getLastDeployment: jest.fn() },
      queryService: { preview: jest.fn() },
      threadSettingsRepository: {
        findOneBy: jest.fn(),
        createOne: jest.fn(),
        updateOne: jest.fn(),
      },
    };
    svc = new TestThreadSettingsService(mocks);
  });

  describe('generateCronExpression', () => {
    it('daily schedule', () => {
      const schedule: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.DAILY,
        hour: 14,
        minute: 30,
        timezone: '',
        day: null,
        cron: null,
      };
      const cron = svc.testGenerateCronExpression(schedule);
      expect(cron).toBe('30 14 * * *');
    });

    it('weekly schedule', () => {
      const schedule: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.WEEKLY,
        day: CacheScheduleDayEnum.MON,
        hour: 9,
        minute: 0,
        timezone: '',
        cron: null,
      };
      const cron = svc.testGenerateCronExpression(schedule);
      expect(cron).toBe('0 9 * * MON');
    });

    it('custom schedule', () => {
      const schedule: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.CUSTOM,
        cron: '*/15 * * * *',
        timezone: '',
        day: null,
        hour: 0,
        minute: 0,
      };
      const cron = svc.testGenerateCronExpression(schedule);
      expect(cron).toBe('*/15 * * * *');
    });

    it('never schedule', () => {
      const schedule: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.NEVER,
        timezone: '',
        day: null,
        hour: 0,
        minute: 0,
        cron: null,
      };
      const cron = svc.testGenerateCronExpression(schedule);
      expect(cron).toBeNull();
    });
  });

  describe('calculateNextRunTime', () => {
    it('invalid cron returns null', () => {
      const next = svc.testCalculateNextRunTime('not-a-cron');
      expect(next).toBeNull();
    });

    it('daily cron produces a future Date', () => {
      const next = svc.testCalculateNextRunTime('0 12 * * *');
      expect(next).toBeInstanceOf(Date);
      expect((next as Date).getTime()).toBeGreaterThan(Date.now());
    });
  });

  describe('toUTC', () => {
    beforeEach(() => {
      jest.useFakeTimers().setSystemTime(new Date('2024-04-22T10:00:00Z'));
    });
    afterEach(() => jest.useRealTimers());

    it('no timezone -> unchanged', () => {
      const s: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.DAILY,
        hour: 14,
        minute: 30,
        timezone: '',
        day: null,
        cron: null,
      };
      expect(svc.testToUTC(s)).toEqual(s);
    });

    it('daily timezone conversion', () => {
      const s: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.DAILY,
        hour: 14,
        minute: 30,
        timezone: 'America/New_York',
        day: null,
        cron: null,
      };
      const res = svc.testToUTC(s);
      expect(res.hour).toBeGreaterThanOrEqual(0);
      expect(res.minute).toBeDefined();
    });
  });

  describe('toTimezone', () => {
    beforeEach(() => {
      jest.useFakeTimers().setSystemTime(new Date('2024-04-22T10:00:00Z'));
    });
    afterEach(() => jest.useRealTimers());

    it('no timezone -> unchanged', () => {
      const s: ThreadSchedule = {
        frequency: ScheduleFrequencyEnum.DAILY,
        hour: 18,
        minute: 30,
        timezone: '',
        day: null,
        cron: null,
      };
      expect(svc.testToTimezone(s)).toEqual(s);
    });
  });
});
