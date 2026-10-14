import { Knex } from 'knex';
import {
  camelCase,
  isPlainObject,
  mapKeys,
  mapValues,
  snakeCase,
} from 'lodash';
import { BaseRepository, IBasicRepository } from './baseRepository';

export interface SavedFullReportGroupByConfig {
  groupBy: string[];
  subtotalColumns: string[];
}

export interface SavedFullReport {
  id: number;
  projectId: number;
  name: string;
  description?: string | null;
  threadResponseId: number;
  groupByConfig?: SavedFullReportGroupByConfig | null;
  rowsPerPage?: number | null;
  createdAt?: string;
  updatedAt?: string;
}

export interface ISavedFullReportRepository
  extends IBasicRepository<SavedFullReport> {
  findByProject(projectId: number): Promise<SavedFullReport[]>;
}

export class SavedFullReportRepository
  extends BaseRepository<SavedFullReport>
  implements ISavedFullReportRepository
{
  // group_by_config is JSONB; the rest are scalars.
  private readonly jsonbColumns = ['groupByConfig'];

  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'saved_full_report' });
  }

  public async findByProject(projectId: number): Promise<SavedFullReport[]> {
    return this.findAllBy({ projectId });
  }

  protected override transformFromDBData = (data: any): SavedFullReport => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const camel = mapKeys(data, (_value, key) => camelCase(key));
    return mapValues(camel, (value, key) => {
      if (this.jsonbColumns.includes(key) && typeof value === 'string') {
        return value ? JSON.parse(value) : null;
      }
      return value;
    }) as SavedFullReport;
  };

  protected override transformToDBData = (data: any) => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const stringified = mapValues(data, (value, key) => {
      if (this.jsonbColumns.includes(key) && value !== null && value !== undefined) {
        return typeof value === 'string' ? value : JSON.stringify(value);
      }
      return value;
    });
    return mapKeys(stringified, (_value, key) => snakeCase(key));
  };
}
