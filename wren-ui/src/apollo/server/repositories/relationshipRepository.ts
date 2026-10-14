import { Knex } from 'knex';
import {
  BaseRepository,
  IBasicRepository,
  IQueryOptions,
} from './baseRepository';
import { RelationData } from '../types';
import { getLogger } from '@server/utils';

const logger = getLogger('RelationRepository');
logger.level = 'debug';

export interface Relation {
  id: number; // ID
  projectId: number; // Reference to project.id
  name: string; // Relation name
  joinType: string; // Join type, eg:"MANY_TO_ONE", "ONE_TO_MANY", "MANY_TO_MANY"
  condition: string; // Join condition, ex: "OrdersModel.custkey = CustomerModel.custkey"
  fromColumnId: number; // from column id, "{fromColumn} {joinType} {toColumn}"
  toColumnId: number; // to column id, "{fromColumn} {joinType} {toColumn}"
  properties: string | null; // Model properties, a json string, the description should be stored here
}

export interface ExtraRelationInfo {
  fromModelId: number;
  fromModelName: string;
  fromModelDisplayName: string;
  fromColumnName: string;
  fromColumnDisplayName: string;
  toModelId: number;
  toModelName: string;
  toModelDisplayName: string;
  toColumnName: string;
  toColumnDisplayName: string;
}

export type RelationInfo = Relation & ExtraRelationInfo;

export interface IRelationRepository extends IBasicRepository<Relation> {
  findRelationsBy(
    filter: { columnIds?: number[]; modelIds?: number[] },
    queryOptions?: IQueryOptions,
  ): Promise<Relation[]>;
  findRelationsByIds(
    ids: number[],
    queryOptions?: IQueryOptions,
  ): Promise<Relation[]>;
  deleteRelationsByColumnIds(
    columnIds: number[],
    queryOptions?: IQueryOptions,
  ): Promise<void>;
  findRelationInfoBy(
    filter: {
      projectId?: number;
      columnIds?: number[];
      modelIds?: number[];
    },
    queryOptions?: IQueryOptions,
  ): Promise<RelationInfo[]>;
  findExistedRelationBetweenModels(
    relation: RelationData,
  ): Promise<RelationInfo[]>;
}

export class RelationRepository
  extends BaseRepository<Relation>
  implements IRelationRepository
{
  constructor(knexPg: Knex) {
    super({ knexPg, tableName: 'relation' });
  }

  // Override createMany so that rows colliding on the (project_id, name)
  // UNIQUE constraint are silently skipped instead of failing the whole
  // batch. ibis-server's FK auto-discovery can emit two FKs that share
  // columns (e.g. AX composite keys), and generateRelationName collapses
  // them to the same name — without ON CONFLICT DO NOTHING the entire
  // onboarding "Define Relations" step fails.
  public async createMany(
    data: Partial<Relation>[],
    queryOptions?: IQueryOptions,
  ) {
    const executer = queryOptions?.tx ? queryOptions.tx : this.knex;
    const batchSize = 100;
    const batchCount = Math.ceil(data.length / batchSize);
    const result: any[] = [];
    for (let i = 0; i < batchCount; i++) {
      const start = i * batchSize;
      const end = Math.min((i + 1) * batchSize, data.length);
      const batchValues = data.slice(start, end);
      const chunk = await executer(this.tableName)
        .insert(batchValues.map(this.transformToDBData))
        .onConflict(['project_id', 'name'])
        .ignore()
        .returning('*');
      const skipped = batchValues.length - chunk.length;
      if (skipped > 0) {
        logger.debug(
          `createMany: ${skipped}/${batchValues.length} row(s) in batch ${i + 1}/${batchCount} ignored due to (project_id, name) conflict`,
        );
      }
      result.push(...chunk);
    }
    return result.map((row) => this.transformFromDBData(row));
  }

  public async findRelationsBy(
    { columnIds, modelIds },
    queryOptions?: IQueryOptions,
  ) {
    let executer = this.knex;
    if (queryOptions && queryOptions.tx) {
      const { tx } = queryOptions;
      executer = tx;
    }
    // select the leftModel name and rightModel name along with relation
    const builder = executer(this.tableName)
      .join(
        'model_column AS fmc',
        `${this.tableName}.from_column_id`,
        '=',
        'fmc.id',
      )
      .join(
        'model_column AS tmc',
        `${this.tableName}.to_column_id`,
        '=',
        'tmc.id',
      );
    if (columnIds && columnIds.length > 0) {
      builder
        .whereIn(`${this.tableName}.from_column_id`, columnIds)
        .orWhereIn(`${this.tableName}.to_column_id`, columnIds);
    }
    if (modelIds && modelIds.length > 0) {
      builder
        .whereIn('fmc.model_id', modelIds)
        .orWhereIn('tmc.model_id', modelIds);
    }

    const result = await builder.select(
      `${this.tableName}.*`,
      'fmc.model_id AS fromModelId',
      'tmc.model_id AS toModelId',
    );
    return result.map((r) => this.transformFromDBData(r));
  }

  public async findRelationsByIds(ids: number[], queryOptions?: IQueryOptions) {
    let executer = this.knex;
    if (queryOptions && queryOptions.tx) {
      const { tx } = queryOptions;
      executer = tx;
    }

    const result = await executer(this.tableName)
      .whereIn('id', ids)
      .select('*');
    return result.map((r) => this.transformFromDBData(r));
  }

  public async deleteRelationsByColumnIds(
    columnIds: number[],
    queryOptions?: IQueryOptions,
  ) {
    if (queryOptions && queryOptions.tx) {
      const { tx } = queryOptions;
      await tx(this.tableName)
        .whereIn('from_column_id', columnIds)
        .orWhereIn('to_column_id', columnIds)
        .delete();
      return;
    }
    await this.knex(this.tableName)
      .whereIn('from_column_id', columnIds)
      .orWhereIn('to_column_id', columnIds)
      .delete();
  }

  public async findRelationInfoBy(filter, queryOptions) {
    const { projectId, columnIds, modelIds } = filter;
    let executer = this.knex;
    if (queryOptions && queryOptions.tx) {
      const { tx } = queryOptions;
      executer = tx;
    }
    // select the leftModel name and rightModel name along with relation
    const builder = executer(this.tableName)
      .join(
        'model_column AS fmc',
        `${this.tableName}.from_column_id`,
        '=',
        'fmc.id',
      )
      .join(
        'model_column AS tmc',
        `${this.tableName}.to_column_id`,
        '=',
        'tmc.id',
      )
      .join('model AS fm', 'fmc.model_id', '=', 'fm.id')
      .join('model AS tm', 'tmc.model_id', '=', 'tm.id');

    if (projectId) {
      builder.where(`${this.tableName}.project_id`, projectId);
    } else if (columnIds && columnIds.length > 0) {
      builder
        .whereIn(`${this.tableName}.from_column_id`, columnIds)
        .orWhereIn(`${this.tableName}.to_column_id`, columnIds);
    } else if (modelIds && modelIds.length > 0) {
      builder
        .whereIn('fmc.model_id', modelIds)
        .orWhereIn('tmc.model_id', modelIds);
    }

    const result = await builder.select(
      `${this.tableName}.*`,
      'fm.id AS fromModelId',
      'fm.reference_name AS fromModelName',
      'fm.display_name AS fromModelDisplayName',
      'tm.id AS toModelId',
      'tm.reference_name AS toModelName',
      'tm.display_name AS toModelDisplayName',
      'fmc.reference_name AS fromColumnName',
      'fmc.display_name AS fromColumnDisplayName',
      'tmc.reference_name AS toColumnName',
      'tmc.display_name AS toColumnDisplayName',
    );
    return result.map((r) => this.transformFromDBData(r)) as RelationInfo[];
  }

  public async findExistedRelationBetweenModels(relation: RelationData) {
    const { fromModelId, fromColumnId, toModelId, toColumnId } = relation;
    const query = this.knex(this.tableName)
      .join(
        'model_column AS fmc',
        `${this.tableName}.from_column_id`,
        '=',
        'fmc.id',
      )
      .join(
        'model_column AS tmc',
        `${this.tableName}.to_column_id`,
        '=',
        'tmc.id',
      )
      // duplicate relationship check
      .whereRaw(
        `fmc.model_id = ? And ${this.tableName}.from_column_id = ? And tmc.model_id = ? And ${this.tableName}.to_column_id = ?`,
        [fromModelId, fromColumnId, toModelId, toColumnId],
      )
      // reverse relationship check
      .orWhereRaw(
        `fmc.model_id = ? And ${this.tableName}.from_column_id = ? And tmc.model_id = ? And ${this.tableName}.to_column_id = ?`,
        [toModelId, toColumnId, fromModelId, fromColumnId],
      )
      .select(`${this.tableName}.*`);
    const result = await query;
    return result.map((r) => this.transformFromDBData(r)) as RelationInfo[];
  }
}
