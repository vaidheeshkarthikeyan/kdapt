import { DataSourceName } from '@server/types';
import {
  Model,
  ModelColumn,
  Project,
  RelationInfo,
} from '@server/repositories';
import { MDLBuilder, MDLBuilderBuildFromOptions } from '@server/mdl/mdlBuilder';
import {
  buildRelationProperties,
  findExtraJoinColumnIds,
  getExtraJoinColumnIds,
} from '../compositeRelation';
import {
  ConstraintType,
  RecommendConstraint,
} from '@server/services/metadataService';

const model = (id: number, sourceTableName: string, referenceName: string) =>
  ({
    id,
    projectId: 1,
    displayName: referenceName,
    sourceTableName,
    referenceName,
    properties: JSON.stringify({ schema: 'AX_DB', table: sourceTableName }),
  }) as Model;

const column = (id: number, modelId: number, name: string) =>
  ({
    id,
    modelId,
    isCalculated: false,
    displayName: name,
    referenceName: name,
    sourceColumnName: name,
    type: 'VARCHAR',
    notNull: false,
    isPk: false,
    properties: null,
  }) as ModelColumn;

// AssetTrans(BOOKID, DATAAREAID, PARTITION) -> AssetBookTable(BOOKID, DATAAREAID, PARTITION)
const trans = model(1, 'AX_DB.AssetTrans', 'AX_DB_AssetTrans');
const book = model(2, 'AX_DB.AssetBookTable', 'AX_DB_AssetBookTable');
const columns = [
  column(11, 1, 'BOOKID'),
  column(12, 1, 'DATAAREAID'),
  column(13, 1, 'PARTITION'),
  column(21, 2, 'BOOKID'),
  column(22, 2, 'DATAAREAID'),
  column(23, 2, 'PARTITION'),
];
const compositeFk = {
  constraintName: 'AssetTrans_BOOKID_AssetBookTable_BOOKID',
  constraintType: ConstraintType.FOREIGN_KEY,
  constraintTable: 'AX_DB.AssetTrans',
  constraintColumn: 'BOOKID',
  constraintedTable: 'AX_DB.AssetBookTable',
  constraintedColumn: 'BOOKID',
  constraintColumns: ['BOOKID', 'DATAAREAID', 'PARTITION'],
  constraintedColumns: ['BOOKID', 'DATAAREAID', 'PARTITION'],
} as RecommendConstraint;

describe('compositeRelation', () => {
  it('resolves the remaining FK column pairs for the leading pair', () => {
    expect(
      findExtraJoinColumnIds(
        [compositeFk],
        trans,
        columns[0],
        book,
        columns[3],
        columns,
      ),
    ).toEqual([
      [12, 22],
      [13, 23],
    ]);
  });

  it('resolves pairs when the relation is defined in the reverse direction', () => {
    expect(
      findExtraJoinColumnIds(
        [compositeFk],
        book,
        columns[3],
        trans,
        columns[0],
        columns,
      ),
    ).toEqual([
      [22, 12],
      [23, 13],
    ]);
  });

  it('returns no pairs when an FK column is missing from the model', () => {
    const withoutPartition = columns.filter((c) => c.id !== 23);
    expect(
      findExtraJoinColumnIds(
        [compositeFk],
        trans,
        columns[0],
        book,
        columns[3],
        withoutPartition,
      ),
    ).toEqual([]);
  });

  it('returns no pairs for single-column FKs and unrelated columns', () => {
    const singleFk = {
      ...compositeFk,
      constraintColumns: ['BOOKID'],
      constraintedColumns: ['BOOKID'],
    };
    expect(
      findExtraJoinColumnIds(
        [singleFk],
        trans,
        columns[0],
        book,
        columns[3],
        columns,
      ),
    ).toEqual([]);
    expect(
      findExtraJoinColumnIds(
        [compositeFk],
        trans,
        columns[1],
        book,
        columns[4],
        columns,
      ),
    ).toEqual([]);
  });

  it('round-trips extra join columns through relation properties', () => {
    const properties = buildRelationProperties('asset books', [[12, 22]]);
    expect(JSON.parse(properties)).toEqual({
      description: 'asset books',
      extraJoinColumnIds: [[12, 22]],
    });
    expect(getExtraJoinColumnIds(properties)).toEqual([[12, 22]]);
    expect(buildRelationProperties(null, [])).toBeNull();
  });

  it('builds an AND-ed MDL condition and hides the bookkeeping key', () => {
    const relations = [
      {
        id: 1,
        projectId: 1,
        name: 'AssetTransBookAssetBookTableBook',
        joinType: 'MANY_TO_ONE',
        fromColumnId: 11,
        toColumnId: 21,
        fromModelId: 1,
        fromModelName: 'AX_DB_AssetTrans',
        fromColumnName: 'BOOKID',
        toModelId: 2,
        toModelName: 'AX_DB_AssetBookTable',
        toColumnName: 'BOOKID',
        properties: buildRelationProperties('asset books', [
          [12, 22],
          [13, 23],
        ]),
      },
    ] as RelationInfo[];
    const manifest = new MDLBuilder({
      project: { id: 1, type: DataSourceName.POSTGRES } as Project,
      models: [trans, book],
      columns,
      nestedColumns: [],
      relations,
      relatedModels: [trans, book],
      relatedColumns: columns,
      relatedRelations: relations,
    } as MDLBuilderBuildFromOptions).build();

    expect(manifest.relationships[0].condition).toBe(
      '"AX_DB_AssetTrans".BOOKID = "AX_DB_AssetBookTable".BOOKID' +
        ' AND "AX_DB_AssetTrans".DATAAREAID = "AX_DB_AssetBookTable".DATAAREAID' +
        ' AND "AX_DB_AssetTrans".PARTITION = "AX_DB_AssetBookTable".PARTITION',
    );
    expect(manifest.relationships[0].properties).toEqual({
      description: 'asset books',
    });
  });
});
