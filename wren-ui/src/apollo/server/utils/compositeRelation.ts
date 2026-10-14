import { isEmpty } from 'lodash';
import { Model, ModelColumn } from '@server/repositories';
import { RecommendConstraint } from '@server/services/metadataService';

// KDAPT: composite foreign-key support for relations.
//
// A relation row stores a single column pair (from_column_id/to_column_id).
// Composite FKs such as AX's (BOOKID, DATAAREAID, PARTITION) need every pair
// in the join, otherwise rows from different companies/partitions match. The
// leading pair stays in from/to_column_id; the remaining pairs are stored as
// column ids under this key in relation.properties, and MDLBuilder ANDs them
// into the relationship condition.
export const EXTRA_JOIN_COLUMNS_KEY = 'extraJoinColumnIds';

// [fromColumnId, toColumnId] for each additional pair, in FK column order.
export type ExtraJoinColumnIds = Array<[number, number]>;

export const getExtraJoinColumnIds = (
  properties: string | null | undefined,
): ExtraJoinColumnIds => {
  if (!properties) return [];
  try {
    const parsed = JSON.parse(properties);
    const value = parsed?.[EXTRA_JOIN_COLUMNS_KEY];
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
};

// Find the FK whose leading pair matches this relation (in either direction)
// and resolve its remaining column pairs to column ids. Returns [] when the
// relation is not a composite FK, or when any of the FK's other columns is
// missing from the models — a partial composite join would still be wrong,
// so the caller keeps the single-pair relation instead.
export const findExtraJoinColumnIds = (
  constraints: RecommendConstraint[],
  fromModel: Model,
  fromColumn: ModelColumn,
  toModel: Model,
  toColumn: ModelColumn,
  columns: ModelColumn[],
): ExtraJoinColumnIds => {
  const findColumnId = (model: Model, sourceColumnName: string) =>
    columns.find(
      (c) => c.modelId === model.id && c.sourceColumnName === sourceColumnName,
    )?.id;

  for (const constraint of constraints) {
    const fromNames = constraint.constraintColumns;
    const toNames = constraint.constraintedColumns;
    if (!fromNames || !toNames || fromNames.length < 2) continue;

    const forward =
      constraint.constraintTable === fromModel.sourceTableName &&
      constraint.constraintedTable === toModel.sourceTableName &&
      constraint.constraintColumn === fromColumn.sourceColumnName &&
      constraint.constraintedColumn === toColumn.sourceColumnName;
    const reverse =
      constraint.constraintTable === toModel.sourceTableName &&
      constraint.constraintedTable === fromModel.sourceTableName &&
      constraint.constraintColumn === toColumn.sourceColumnName &&
      constraint.constraintedColumn === fromColumn.sourceColumnName;
    if (!forward && !reverse) continue;

    const pairs: ExtraJoinColumnIds = [];
    for (let i = 1; i < fromNames.length; i++) {
      const fromId = forward
        ? findColumnId(fromModel, fromNames[i])
        : findColumnId(fromModel, toNames[i]);
      const toId = forward
        ? findColumnId(toModel, toNames[i])
        : findColumnId(toModel, fromNames[i]);
      if (!fromId || !toId) return [];
      pairs.push([fromId, toId]);
    }
    return pairs;
  }
  return [];
};

// Build relation.properties JSON, merging description and extra join columns.
export const buildRelationProperties = (
  description: string | undefined | null,
  extraJoinColumnIds: ExtraJoinColumnIds,
): string | null => {
  const properties: Record<string, any> = {};
  if (description) properties.description = description;
  if (extraJoinColumnIds.length > 0) {
    properties[EXTRA_JOIN_COLUMNS_KEY] = extraJoinColumnIds;
  }
  return isEmpty(properties) ? null : JSON.stringify(properties);
};
