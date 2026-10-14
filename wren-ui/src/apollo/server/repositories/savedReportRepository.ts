import { Knex } from 'knex';
import { camelCase, isPlainObject, mapKeys, snakeCase } from 'lodash';
import { BaseRepository, IBasicRepository } from './baseRepository';

export interface SavedReport {
  id: number;
  projectId: number;
  name: string;
  description?: string | null;
  threadResponseId: number;
  templateId: number;
  createdAt?: string;
  updatedAt?: string;
}

export interface ISavedReportRepository extends IBasicRepository<SavedReport> {
  findByProject(projectId: number): Promise<SavedReport[]>;
}

export class SavedReportRepository
  extends BaseRepository<SavedReport>
  implements ISavedReportRepository
{
  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'saved_report' });
  }

  public async findByProject(projectId: number): Promise<SavedReport[]> {
    return this.findAllBy({ projectId });
  }

  protected override transformFromDBData = (data: any): SavedReport => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    return mapKeys(data, (_value, key) => camelCase(key)) as SavedReport;
  };

  protected override transformToDBData = (data: any) => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    return mapKeys(data, (_value, key) => snakeCase(key));
  };
}
