export interface CreateModelData {
  sourceTableName: string;
  fields: [string];
  primaryKey: string;
}

export interface UpdateModelData {
  fields: [string];
  primaryKey: string;
}

export interface NestedColumnMetadataInput {
  id: number;
  displayName: string;
  description: string;
}

export interface ColumnMetadataInput {
  id: number;
  displayName: string;
  description: string;
}

export interface CalculatedFieldMetadataInput {
  id: number;
  description: string;
}

export interface RelationshipMetadataInput {
  id: number;
  description: string;
}

export interface ViewColumnMetadataInput {
  referenceName: string;
  description: string;
}

export interface UpdateModelMetadataInput {
  displayName: string;
  description: string;
  columns: Array<ColumnMetadataInput>;
  nestedColumns: Array<NestedColumnMetadataInput>;
  calculatedFields: Array<CalculatedFieldMetadataInput>;
  relationships: Array<RelationshipMetadataInput>;
}

export interface UpdateViewMetadataInput {
  displayName: string;
  description: string;
  columns: Array<ViewColumnMetadataInput>;
}

export enum ExpressionName {
  // Aggregations
  AVG = 'AVG',
  COUNT = 'COUNT',
  COUNT_DISTINCT = 'COUNT_DISTINCT',
  MAX = 'MAX',
  MIN = 'MIN',
  SUM = 'SUM',
  STDDEV = 'STDDEV',
  VARIANCE = 'VARIANCE',
  STRING_AGG = 'STRING_AGG',

  // Math
  ABS = 'ABS',
  CBRT = 'CBRT',
  CEIL = 'CEIL',
  EXP = 'EXP',
  FLOOR = 'FLOOR',
  LN = 'LN',
  LOG10 = 'LOG10',
  ROUND = 'ROUND',
  SIGN = 'SIGN',
  SQRT = 'SQRT',

  // String
  LENGTH = 'LENGTH',
  LOWER = 'LOWER',
  UPPER = 'UPPER',
  TRIM = 'TRIM',
  LTRIM = 'LTRIM',
  RTRIM = 'RTRIM',
  INITCAP = 'INITCAP',
  REVERSE = 'REVERSE',
  MD5 = 'MD5',

  // Date / Time (single-column)
  EXTRACT_YEAR = 'EXTRACT_YEAR',
  EXTRACT_MONTH = 'EXTRACT_MONTH',
  EXTRACT_DAY = 'EXTRACT_DAY',
  EXTRACT_QUARTER = 'EXTRACT_QUARTER',
  EXTRACT_WEEK = 'EXTRACT_WEEK',
  EXTRACT_DOW = 'EXTRACT_DOW',
  EXTRACT_HOUR = 'EXTRACT_HOUR',
  DATE_TRUNC_DAY = 'DATE_TRUNC_DAY',
  DATE_TRUNC_MONTH = 'DATE_TRUNC_MONTH',
  DATE_TRUNC_QUARTER = 'DATE_TRUNC_QUARTER',
  DATE_TRUNC_YEAR = 'DATE_TRUNC_YEAR',

  // Boolean / null
  IS_NULL = 'IS_NULL',
  IS_NOT_NULL = 'IS_NOT_NULL',

  // Cast
  CAST_TEXT = 'CAST_TEXT',
  CAST_INT = 'CAST_INT',
  CAST_NUMERIC = 'CAST_NUMERIC',
  CAST_DATE = 'CAST_DATE',
  CAST_TIMESTAMP = 'CAST_TIMESTAMP',
}

export interface CreateCalculatedFieldData {
  modelId: number;
  name: string; //displayName
  expression?: ExpressionName;
  lineage?: number[];
  customExpression?: string;
}

export interface UpdateCalculatedFieldData {
  name: string; //displayName
  expression?: ExpressionName;
  lineage?: number[];
  customExpression?: string;
}

export interface CheckCalculatedFieldCanQueryData {
  referenceName: string;
  expression?: ExpressionName;
  lineage?: number[];
  customExpression?: string;
}

export interface PreviewSQLData {
  sql: string;
  projectId?: string;
  limit?: number;
  dryRun?: boolean;
}
