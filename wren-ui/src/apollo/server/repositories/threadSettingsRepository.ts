import { Knex } from 'knex';
import { BaseRepository, IBasicRepository } from './baseRepository';
import {
  camelCase,
  isPlainObject,
  mapKeys,
  mapValues,
  snakeCase,
} from 'lodash';

export type ThreadType =
  | 'DEFAULT'
  | 'ANALYTICS'
  | 'PREDICTION'
  | 'SCHEDULED'
  | 'ARCHIVED';

export interface ThreadSettingsSchedule {
  scheduleFrequency?: string | null;
  scheduleTimezone?: string | null;
  scheduleCron?: string | null;
  nextScheduledAt?: Date | null;
}

export interface ThreadSettings {
  id: number;
  threadId: number;
  type: ThreadType;
  pinned: boolean;
  archived: boolean;
  tags?: string[] | Record<string, any> | null;
  cacheEnabled: boolean;
  scheduleFrequency?: string | null;
  scheduleTimezone?: string | null;
  scheduleCron?: string | null;
  nextScheduledAt?: Date | null;
}

export interface IThreadSettingsRepository
  extends IBasicRepository<ThreadSettings> {
  findOneByThreadId(threadId: number): Promise<ThreadSettings | null>;
}

export class ThreadSettingsRepository
  extends BaseRepository<ThreadSettings>
  implements IThreadSettingsRepository
{
  private readonly jsonbColumns = ['tags'];

  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'thread_settings' });
  }

  public async findOneByThreadId(
    threadId: number,
  ): Promise<ThreadSettings | null> {
    const row = await this.knex(this.tableName)
      .where(this.transformToDBData({ threadId }))
      .first();
    return row ? this.transformFromDBData(row) : null;
  }

  protected override transformFromDBData = (data: any): ThreadSettings => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const camelCaseData = mapKeys(data, (_value, key) => camelCase(key));
    const transformData = mapValues(camelCaseData, (value, key) => {
      if (this.jsonbColumns.includes(key)) {
        if (typeof value === 'string') {
          return value ? JSON.parse(value) : value;
        } else {
          return value;
        }
      }
      return value;
    });
    return transformData as ThreadSettings;
  };

  protected override transformToDBData = (data: any) => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const transformedData = mapValues(data, (value, key) => {
      if (this.jsonbColumns.includes(key)) {
        return JSON.stringify(value);
      } else {
        return value;
      }
    });
    return mapKeys(transformedData, (_value, key) => snakeCase(key));
  };
}
