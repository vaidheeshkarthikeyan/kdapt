import { ThreadCacheBackgroundTracker } from '../threadCacheBackgroundTracker';
import { ScheduleFrequencyEnum } from '@server/models/dashboard';

class TestTracker extends ThreadCacheBackgroundTracker {
  public async runOnce() {
    // @ts-expect-error private access for test
    return this.checkAndRefreshCaches();
  }
}

describe('ThreadCacheBackgroundTracker', () => {
  let mocks: any;
  let tracker: TestTracker;
  let setIntervalSpy: jest.SpiedFunction<typeof global.setInterval>;

  beforeEach(() => {
    jest.useFakeTimers().setSystemTime(new Date('2024-04-22T10:00:00Z'));
    setIntervalSpy = jest
      .spyOn(global, 'setInterval')
      .mockImplementation((() => 0) as any);

    mocks = {
      threadSettingsRepository: {
        findAllBy: jest.fn(),
        updateOne: jest.fn(),
      },
      projectService: {
        getCurrentProject: jest.fn().mockResolvedValue({ id: 1 }),
      },
      deployService: {
        getLastDeployment: jest
          .fn()
          .mockResolvedValue({ manifest: { foo: 'bar' } }),
      },
      queryService: { preview: jest.fn().mockResolvedValue(undefined) },
      askingService: {
        getResponsesWithThread: jest.fn(),
      },
    };

    tracker = new TestTracker(mocks);
  });

  afterEach(() => {
    jest.useRealTimers();
    setIntervalSpy.mockRestore();
    jest.resetAllMocks();
  });

  it('refreshes eligible threads and advances nextScheduledAt', async () => {
    const past = new Date(Date.now() - 60_000);
    const settings = [
      {
        id: 10,
        threadId: 100,
        cacheEnabled: true,
        scheduleCron: '*/1 * * * *',
        scheduleFrequency: ScheduleFrequencyEnum.CUSTOM,
        scheduleTimezone: '',
        nextScheduledAt: past,
      },
    ];

    mocks.threadSettingsRepository.findAllBy.mockResolvedValue(settings);
    mocks.askingService.getResponsesWithThread.mockResolvedValue([
      { id: 1, sql: 'select 1' },
    ]);

    await tracker.runOnce();

    expect(mocks.queryService.preview).toHaveBeenCalledWith(
      'select 1',
      expect.objectContaining({ refresh: true, cacheEnabled: true }),
    );
    expect(mocks.threadSettingsRepository.updateOne).toHaveBeenCalledWith(
      10,
      expect.objectContaining({ nextScheduledAt: expect.any(Date) }),
    );
  });

  it('skips threads missing scheduleCron or nextScheduledAt', async () => {
    const settings = [
      {
        id: 1,
        threadId: 1,
        cacheEnabled: true,
        scheduleCron: null,
        nextScheduledAt: new Date(),
      },
      {
        id: 2,
        threadId: 2,
        cacheEnabled: true,
        scheduleCron: '*/1 * * * *',
        nextScheduledAt: null,
      },
    ];
    mocks.threadSettingsRepository.findAllBy.mockResolvedValue(settings);

    await tracker.runOnce();

    expect(mocks.queryService.preview).not.toHaveBeenCalled();
    expect(mocks.threadSettingsRepository.updateOne).not.toHaveBeenCalled();
  });

  it('skips when no responses or latest has no SQL', async () => {
    const past = new Date(Date.now() - 60_000);
    const settings = [
      {
        id: 10,
        threadId: 100,
        cacheEnabled: true,
        scheduleCron: '*/1 * * * *',
        scheduleFrequency: ScheduleFrequencyEnum.CUSTOM,
        scheduleTimezone: '',
        nextScheduledAt: past,
      },
    ];
    mocks.threadSettingsRepository.findAllBy.mockResolvedValue(settings);

    // Case 1: no responses
    mocks.askingService.getResponsesWithThread.mockResolvedValueOnce([]);
    await tracker.runOnce();

    // Case 2: latest has no sql
    mocks.askingService.getResponsesWithThread.mockResolvedValueOnce([
      { id: 1, sql: null },
    ]);
    await tracker.runOnce();

    expect(mocks.queryService.preview).not.toHaveBeenCalled();
    // No update because we skipped
    expect(mocks.threadSettingsRepository.updateOne).not.toHaveBeenCalled();
  });
});
