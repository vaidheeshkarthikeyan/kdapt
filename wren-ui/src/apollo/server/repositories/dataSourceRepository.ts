import { Knex } from 'knex';
import { camelCase, isPlainObject, isEmpty, mapKeys, mapValues, snakeCase } from 'lodash';
import { BaseRepository, IBasicRepository } from './baseRepository';
import { DataSourceName } from '@server/types';
import { WREN_AI_CONNECTION_INFO } from './projectRepository';

export interface DataSource {
  id: number;
  displayName: string;
  type: DataSourceName;
  connectionInfo: WREN_AI_CONNECTION_INFO;
  version?: string;
  sampleDataset?: string;
}

export interface IDataSourceRepository extends IBasicRepository<DataSource> {}

export class DataSourceRepository
  extends BaseRepository<DataSource>
  implements IDataSourceRepository
{
  private jsonTypeColumns = ['connection_info'];

  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'data_source' });
  }

  public override transformFromDBData = (data: any): DataSource => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected db data');
    }
    const formattedData = mapValues(data, (value, key) => {
      if (this.jsonTypeColumns.includes(key) && typeof value === 'string') {
        return isEmpty(value) ? {} : JSON.parse(value);
      }
      if (key === 'type') {
        return DataSourceName[value] ?? value;
      }
      return value;
    });
    const camelCaseData = mapKeys(formattedData, (_value, key) => camelCase(key));
    return camelCaseData as DataSource;
  };

  public override transformToDBData = (data: any) => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected db data');
    }
    const snakeCaseData = mapKeys(data, (_value, key) => snakeCase(key));
    return mapValues(snakeCaseData, (value, key) => {
      if (this.jsonTypeColumns.includes(key) && typeof value !== 'string') {
        return JSON.stringify(value);
      }
      return value;
    });
  };
}
