import { Knex } from 'knex';
import {
  camelCase,
  isPlainObject,
  mapKeys,
  mapValues,
  snakeCase,
} from 'lodash';
import { BaseRepository, IBasicRepository } from './baseRepository';
import { ReportTemplateConfig } from '@server/data/reportTemplates';

export interface ReportTemplate {
  id: number;
  projectId: number;
  name: string;
  isBuiltIn: boolean;
  config: ReportTemplateConfig;
  createdAt?: string;
  updatedAt?: string;
}

export interface IReportTemplateRepository
  extends IBasicRepository<ReportTemplate> {
  findByProject(projectId: number): Promise<ReportTemplate[]>;
}

export class ReportTemplateRepository
  extends BaseRepository<ReportTemplate>
  implements IReportTemplateRepository
{
  private readonly jsonbColumns = ['config'];

  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'report_template' });
  }

  public async findByProject(projectId: number): Promise<ReportTemplate[]> {
    return this.findAllBy({ projectId });
  }

  protected override transformFromDBData = (data: any): ReportTemplate => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const camelCaseData = mapKeys(data, (_value, key) => camelCase(key));
    const transformData = mapValues(camelCaseData, (value, key) => {
      if (this.jsonbColumns.includes(key)) {
        if (typeof value === 'string') {
          return value ? JSON.parse(value) : value;
        }
        return value;
      }
      return value;
    });
    return transformData as ReportTemplate;
  };

  protected override transformToDBData = (data: any) => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const transformedData = mapValues(data, (value, key) => {
      if (this.jsonbColumns.includes(key)) {
        return JSON.stringify(value);
      }
      return value;
    });
    return mapKeys(transformedData, (_value, key) => snakeCase(key));
  };
}
