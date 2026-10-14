import { Knex } from 'knex';
import {
  camelCase,
  isPlainObject,
  mapKeys,
  mapValues,
  snakeCase,
} from 'lodash';
import { BaseRepository, IBasicRepository } from './baseRepository';

export interface SavedDrillDownPivotConfig {
  rows: string[];
  cols: string[];
  values: Array<{ field: string; aggregation: string }>;
  totals?: {
    rowGrandTotals?: boolean;
    rowSubTotals?: boolean;
    colGrandTotals?: boolean;
    colSubTotals?: boolean;
  };
}

export interface SavedDrillDownStackEntry {
  dimensionKey: string;
  filterValue: string | number | null;
  label: string;
}

export interface SavedDrillDown {
  id: number;
  projectId: number;
  name: string;
  description?: string | null;
  threadResponseId: number;
  pivotConfig: SavedDrillDownPivotConfig;
  drillStack?: SavedDrillDownStackEntry[] | null;
  rowsPerPage?: number | null;
  createdAt?: string;
  updatedAt?: string;
}

export interface ISavedDrillDownRepository
  extends IBasicRepository<SavedDrillDown> {
  findByProject(projectId: number): Promise<SavedDrillDown[]>;
}

export class SavedDrillDownRepository
  extends BaseRepository<SavedDrillDown>
  implements ISavedDrillDownRepository
{
  // pivot_config + drill_stack are JSONB; the rest are scalars.
  private readonly jsonbColumns = ['pivotConfig', 'drillStack'];

  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'saved_drill_down' });
  }

  public async findByProject(projectId: number): Promise<SavedDrillDown[]> {
    return this.findAllBy({ projectId });
  }

  protected override transformFromDBData = (data: any): SavedDrillDown => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const camel = mapKeys(data, (_value, key) => camelCase(key));
    return mapValues(camel, (value, key) => {
      if (this.jsonbColumns.includes(key) && typeof value === 'string') {
        return value ? JSON.parse(value) : null;
      }
      return value;
    }) as SavedDrillDown;
  };

  protected override transformToDBData = (data: any) => {
    if (!isPlainObject(data)) {
      throw new Error('Unexpected dbdata');
    }
    const stringified = mapValues(data, (value, key) => {
      if (
        this.jsonbColumns.includes(key) &&
        value !== null &&
        value !== undefined
      ) {
        return typeof value === 'string' ? value : JSON.stringify(value);
      }
      return value;
    });
    return mapKeys(stringified, (_value, key) => snakeCase(key));
  };
}
