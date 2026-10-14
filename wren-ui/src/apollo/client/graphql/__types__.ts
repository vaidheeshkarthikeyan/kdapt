import { gql } from '@apollo/client';
export type Maybe<T> = T | null;
export type InputMaybe<T> = Maybe<T>;
export type Exact<T extends { [key: string]: unknown }> = { [K in keyof T]: T[K] };
export type MakeOptional<T, K extends keyof T> = Omit<T, K> & { [SubKey in K]?: Maybe<T[SubKey]> };
export type MakeMaybe<T, K extends keyof T> = Omit<T, K> & { [SubKey in K]: Maybe<T[SubKey]> };
/** All built-in and custom scalars, mapped to their actual values */
export type Scalars = {
  ID: string;
  String: string;
  Boolean: boolean;
  Int: number;
  Float: number;
  DialectSQL: any;
  JSON: any;
};

export type AdjustDrillDownInput = {
  hint: Scalars['String'];
  priorPivotConfig: Scalars['JSON'];
};

export type AdjustThreadResponseChartInput = {
  /** Chart type. Required for the legacy Vega-Lite tab; the new AntD-Plots Charts tab leaves this null and uses the hint field instead. */
  chartType?: InputMaybe<ChartType>;
  color?: InputMaybe<Scalars['String']>;
  /** Free-form natural-language refinement for the AntD-Plots adjustment pipeline. */
  hint?: InputMaybe<Scalars['String']>;
  theta?: InputMaybe<Scalars['String']>;
  xAxis?: InputMaybe<Scalars['String']>;
  xOffset?: InputMaybe<Scalars['String']>;
  yAxis?: InputMaybe<Scalars['String']>;
};

export type AdjustThreadResponseInput = {
  sql?: InputMaybe<Scalars['String']>;
  sqlGenerationReasoning?: InputMaybe<Scalars['String']>;
  tables?: InputMaybe<Array<Scalars['String']>>;
};

export type AdjustmentTask = {
  __typename?: 'AdjustmentTask';
  error?: Maybe<Error>;
  invalidSql?: Maybe<Scalars['String']>;
  queryId?: Maybe<Scalars['String']>;
  sql?: Maybe<Scalars['String']>;
  status?: Maybe<AskingTaskStatus>;
  traceId?: Maybe<Scalars['String']>;
};

export type ApiHistoryFilterInput = {
  apiType?: InputMaybe<ApiType>;
  endDate?: InputMaybe<Scalars['String']>;
  projectId?: InputMaybe<Scalars['Int']>;
  startDate?: InputMaybe<Scalars['String']>;
  statusCode?: InputMaybe<Scalars['Int']>;
  threadId?: InputMaybe<Scalars['String']>;
};

export type ApiHistoryPaginatedResponse = {
  __typename?: 'ApiHistoryPaginatedResponse';
  hasMore: Scalars['Boolean'];
  items: Array<ApiHistoryResponse>;
  total: Scalars['Int'];
};

export type ApiHistoryPaginationInput = {
  limit: Scalars['Int'];
  offset: Scalars['Int'];
};

export type ApiHistoryResponse = {
  __typename?: 'ApiHistoryResponse';
  apiType: ApiType;
  createdAt: Scalars['String'];
  durationMs?: Maybe<Scalars['Int']>;
  headers?: Maybe<Scalars['JSON']>;
  id: Scalars['String'];
  projectId: Scalars['Int'];
  requestPayload?: Maybe<Scalars['JSON']>;
  responsePayload?: Maybe<Scalars['JSON']>;
  statusCode?: Maybe<Scalars['Int']>;
  threadId?: Maybe<Scalars['String']>;
  updatedAt: Scalars['String'];
};

export enum ApiType {
  ASK = 'ASK',
  CREATE_INSTRUCTION = 'CREATE_INSTRUCTION',
  CREATE_SQL_PAIR = 'CREATE_SQL_PAIR',
  DELETE_INSTRUCTION = 'DELETE_INSTRUCTION',
  DELETE_SQL_PAIR = 'DELETE_SQL_PAIR',
  GENERATE_SQL = 'GENERATE_SQL',
  GENERATE_SUMMARY = 'GENERATE_SUMMARY',
  GENERATE_VEGA_CHART = 'GENERATE_VEGA_CHART',
  GET_INSTRUCTIONS = 'GET_INSTRUCTIONS',
  GET_MODELS = 'GET_MODELS',
  GET_SQL_PAIRS = 'GET_SQL_PAIRS',
  RUN_SQL = 'RUN_SQL',
  STREAM_ASK = 'STREAM_ASK',
  STREAM_GENERATE_SQL = 'STREAM_GENERATE_SQL',
  UPDATE_INSTRUCTION = 'UPDATE_INSTRUCTION',
  UPDATE_SQL_PAIR = 'UPDATE_SQL_PAIR'
}

export type AskingTask = {
  __typename?: 'AskingTask';
  candidates: Array<ResultCandidate>;
  error?: Maybe<Error>;
  intentReasoning?: Maybe<Scalars['String']>;
  invalidSql?: Maybe<Scalars['String']>;
  queryId?: Maybe<Scalars['String']>;
  rephrasedQuestion?: Maybe<Scalars['String']>;
  retrievedTables?: Maybe<Array<Scalars['String']>>;
  sqlGenerationReasoning?: Maybe<Scalars['String']>;
  status: AskingTaskStatus;
  traceId?: Maybe<Scalars['String']>;
  type?: Maybe<AskingTaskType>;
};

export type AskingTaskInput = {
  question: Scalars['String'];
  threadId?: InputMaybe<Scalars['Int']>;
};

export enum AskingTaskStatus {
  CORRECTING = 'CORRECTING',
  FAILED = 'FAILED',
  FINISHED = 'FINISHED',
  GENERATING = 'GENERATING',
  PLANNING = 'PLANNING',
  SEARCHING = 'SEARCHING',
  STOPPED = 'STOPPED',
  UNDERSTANDING = 'UNDERSTANDING'
}

export enum AskingTaskType {
  GENERAL = 'GENERAL',
  MISLEADING_QUERY = 'MISLEADING_QUERY',
  TEXT_TO_SQL = 'TEXT_TO_SQL'
}

export type AssignRoleInput = {
  projectId: Scalars['Int'];
  roleName: Scalars['String'];
  userId: Scalars['Int'];
};

export type AuthLoginInput = {
  email: Scalars['String'];
  password: Scalars['String'];
};

export type AuthLoginResult = {
  __typename?: 'AuthLoginResult';
  accessToken: Scalars['String'];
  expiresAt: Scalars['String'];
  user: AuthUser;
};

export type AuthSignupInput = {
  email: Scalars['String'];
  fullName?: InputMaybe<Scalars['String']>;
  password: Scalars['String'];
};

export type AuthUser = {
  __typename?: 'AuthUser';
  email: Scalars['String'];
  externalId: Scalars['String'];
  fullName?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  isAdmin: Scalars['Boolean'];
  lastActiveProjectId?: Maybe<Scalars['Int']>;
  status: Scalars['String'];
};

export enum CacheScheduleDayEnum {
  FRI = 'FRI',
  MON = 'MON',
  SAT = 'SAT',
  SUN = 'SUN',
  THU = 'THU',
  TUE = 'TUE',
  WED = 'WED'
}

export type CalculatedFieldInput = {
  diagram?: InputMaybe<Scalars['JSON']>;
  expression: Scalars['String'];
  lineage: Array<Scalars['Int']>;
  name: Scalars['String'];
};

export type CalculatedFieldValidationResponse = {
  __typename?: 'CalculatedFieldValidationResponse';
  message?: Maybe<Scalars['String']>;
  valid: Scalars['Boolean'];
};

export enum ChartTaskStatus {
  FAILED = 'FAILED',
  FETCHING = 'FETCHING',
  FINISHED = 'FINISHED',
  GENERATING = 'GENERATING',
  STOPPED = 'STOPPED'
}

export enum ChartType {
  AREA = 'AREA',
  BAR = 'BAR',
  GROUPED_BAR = 'GROUPED_BAR',
  LINE = 'LINE',
  MULTI_LINE = 'MULTI_LINE',
  PIE = 'PIE',
  STACKED_BAR = 'STACKED_BAR'
}

export type CompactColumn = {
  __typename?: 'CompactColumn';
  name: Scalars['String'];
  properties?: Maybe<Scalars['JSON']>;
  type: Scalars['String'];
};

export type CompactTable = {
  __typename?: 'CompactTable';
  columns: Array<CompactColumn>;
  name: Scalars['String'];
  properties?: Maybe<Scalars['JSON']>;
};

export type CreateCalculatedFieldInput = {
  customExpression?: InputMaybe<Scalars['String']>;
  expression?: InputMaybe<ExpressionName>;
  lineage?: InputMaybe<Array<Scalars['Int']>>;
  modelId: Scalars['Int'];
  name: Scalars['String'];
};

export type CreateDashboardItemInput = {
  itemType: DashboardItemType;
  responseId: Scalars['Int'];
};

export type CreateDataSourceInput = {
  connectionInfo: Scalars['JSON'];
  displayName: Scalars['String'];
  sampleDataset?: InputMaybe<Scalars['String']>;
  type: DataSourceName;
  version?: InputMaybe<Scalars['String']>;
};

export type CreateInstructionInput = {
  instruction: Scalars['String'];
  isDefault: Scalars['Boolean'];
  questions: Array<Scalars['String']>;
};

export type CreateModelInput = {
  fields: Array<Scalars['String']>;
  primaryKey?: InputMaybe<Scalars['String']>;
  sourceTableName: Scalars['String'];
};

export type CreateModelSetInput = {
  catalog?: InputMaybe<Scalars['String']>;
  dataSourceId: Scalars['Int'];
  displayName: Scalars['String'];
  schema?: InputMaybe<Scalars['String']>;
};

export type CreateReportTemplateInput = {
  config: Scalars['JSON'];
  name: Scalars['String'];
};

export type CreateSavedDrillDownInput = {
  description?: InputMaybe<Scalars['String']>;
  drillStack?: InputMaybe<Scalars['JSON']>;
  name: Scalars['String'];
  pivotConfig: Scalars['JSON'];
  rowsPerPage?: InputMaybe<Scalars['Int']>;
  threadResponseId: Scalars['Int'];
};

export type CreateSavedFullReportInput = {
  description?: InputMaybe<Scalars['String']>;
  groupByConfig?: InputMaybe<Scalars['JSON']>;
  name: Scalars['String'];
  rowsPerPage?: InputMaybe<Scalars['Int']>;
  threadResponseId: Scalars['Int'];
};

export type CreateSavedReportInput = {
  description?: InputMaybe<Scalars['String']>;
  name: Scalars['String'];
  templateId: Scalars['Int'];
  threadResponseId: Scalars['Int'];
};

export type CreateSimpleMetricInput = {
  cached: Scalars['Boolean'];
  description?: InputMaybe<Scalars['String']>;
  dimension: Array<DimensionInput>;
  displayName: Scalars['String'];
  measure: Array<SimpleMeasureInput>;
  model: Scalars['String'];
  name: Scalars['String'];
  properties: Scalars['JSON'];
  refreshTime?: InputMaybe<Scalars['String']>;
  timeGrain: Array<TimeGrainInput>;
};

export type CreateSqlPairInput = {
  question: Scalars['String'];
  sql: Scalars['String'];
};

export type CreateThreadInput = {
  question?: InputMaybe<Scalars['String']>;
  sql?: InputMaybe<Scalars['String']>;
  taskId?: InputMaybe<Scalars['String']>;
};

export type CreateThreadResponseInput = {
  question?: InputMaybe<Scalars['String']>;
  sql?: InputMaybe<Scalars['String']>;
  taskId?: InputMaybe<Scalars['String']>;
};

export type CreateViewInput = {
  name: Scalars['String'];
  responseId: Scalars['Int'];
};

export type CustomFieldInput = {
  expression: Scalars['String'];
  name: Scalars['String'];
};

export type Dashboard = {
  __typename?: 'Dashboard';
  cacheEnabled: Scalars['Boolean'];
  id: Scalars['Int'];
  name: Scalars['String'];
  nextScheduledAt?: Maybe<Scalars['String']>;
  projectId: Scalars['Int'];
  scheduleCron?: Maybe<Scalars['String']>;
  scheduleFrequency?: Maybe<ScheduleFrequencyEnum>;
  scheduleTimezone?: Maybe<Scalars['String']>;
};

export type DashboardItem = {
  __typename?: 'DashboardItem';
  dashboardId: Scalars['Int'];
  detail: DashboardItemDetail;
  displayName?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  layout: DashboardItemLayout;
  type: DashboardItemType;
};

export type DashboardItemDetail = {
  __typename?: 'DashboardItemDetail';
  chartSchema?: Maybe<Scalars['JSON']>;
  sql: Scalars['String'];
};

export type DashboardItemLayout = {
  __typename?: 'DashboardItemLayout';
  h: Scalars['Int'];
  w: Scalars['Int'];
  x: Scalars['Int'];
  y: Scalars['Int'];
};

export enum DashboardItemType {
  AREA = 'AREA',
  BAR = 'BAR',
  GROUPED_BAR = 'GROUPED_BAR',
  LINE = 'LINE',
  MULTI_LINE = 'MULTI_LINE',
  NEW_CHART = 'NEW_CHART',
  NUMBER = 'NUMBER',
  PIE = 'PIE',
  STACKED_BAR = 'STACKED_BAR',
  TABLE = 'TABLE'
}

export type DashboardItemWhereInput = {
  id: Scalars['Int'];
};

export type DashboardSchedule = {
  __typename?: 'DashboardSchedule';
  cron?: Maybe<Scalars['String']>;
  day?: Maybe<CacheScheduleDayEnum>;
  frequency?: Maybe<ScheduleFrequencyEnum>;
  hour?: Maybe<Scalars['Int']>;
  minute?: Maybe<Scalars['Int']>;
  timezone?: Maybe<Scalars['String']>;
};

export type DataSource = {
  __typename?: 'DataSource';
  properties: Scalars['JSON'];
  sampleDataset?: Maybe<SampleDatasetName>;
  type: DataSourceName;
};

export type DataSourceInput = {
  properties: Scalars['JSON'];
  type: DataSourceName;
};

export enum DataSourceName {
  ATHENA = 'ATHENA',
  BIG_QUERY = 'BIG_QUERY',
  CLICK_HOUSE = 'CLICK_HOUSE',
  DUCKDB = 'DUCKDB',
  MSSQL = 'MSSQL',
  MYSQL = 'MYSQL',
  ORACLE = 'ORACLE',
  POSTGRES = 'POSTGRES',
  REDSHIFT = 'REDSHIFT',
  SNOWFLAKE = 'SNOWFLAKE',
  TRINO = 'TRINO'
}

export type DataSourceRecord = {
  __typename?: 'DataSourceRecord';
  connectionInfo?: Maybe<Scalars['JSON']>;
  displayName: Scalars['String'];
  id: Scalars['Int'];
  sampleDataset?: Maybe<Scalars['String']>;
  type: DataSourceName;
  version?: Maybe<Scalars['String']>;
};

export type DataSourceWhereInput = {
  id: Scalars['Int'];
};

export type DeleteDashboardItemInput = {
  itemId: Scalars['Int'];
};

export type DetailStep = {
  __typename?: 'DetailStep';
  cteName?: Maybe<Scalars['String']>;
  sql: Scalars['String'];
  summary: Scalars['String'];
};

export type DetailedAffectedCalculatedFields = {
  __typename?: 'DetailedAffectedCalculatedFields';
  displayName: Scalars['String'];
  referenceName: Scalars['String'];
  type: Scalars['String'];
};

export type DetailedAffectedRelationships = {
  __typename?: 'DetailedAffectedRelationships';
  displayName: Scalars['String'];
  referenceName: Scalars['String'];
};

export type DetailedChangeColumn = {
  __typename?: 'DetailedChangeColumn';
  displayName: Scalars['String'];
  sourceColumnName: Scalars['String'];
  type: Scalars['String'];
};

export type DetailedChangeTable = {
  __typename?: 'DetailedChangeTable';
  calculatedFields: Array<DetailedAffectedCalculatedFields>;
  columns: Array<DetailedChangeColumn>;
  displayName: Scalars['String'];
  relationships: Array<DetailedAffectedRelationships>;
  sourceTableName: Scalars['String'];
};

export type DetailedColumn = {
  __typename?: 'DetailedColumn';
  displayName: Scalars['String'];
  isCalculated: Scalars['Boolean'];
  nestedColumns?: Maybe<Array<DetailedNestedColumn>>;
  notNull: Scalars['Boolean'];
  properties: Scalars['JSON'];
  referenceName: Scalars['String'];
  sourceColumnName: Scalars['String'];
  type?: Maybe<Scalars['String']>;
};

export type DetailedDashboard = {
  __typename?: 'DetailedDashboard';
  cacheEnabled: Scalars['Boolean'];
  description?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  items: Array<DashboardItem>;
  name: Scalars['String'];
  nextScheduledAt?: Maybe<Scalars['String']>;
  schedule?: Maybe<DashboardSchedule>;
};

export type DetailedModel = {
  __typename?: 'DetailedModel';
  cached: Scalars['Boolean'];
  calculatedFields?: Maybe<Array<Maybe<DetailedColumn>>>;
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  fields?: Maybe<Array<Maybe<DetailedColumn>>>;
  primaryKey?: Maybe<Scalars['String']>;
  properties: Scalars['JSON'];
  refSql: Scalars['String'];
  referenceName: Scalars['String'];
  refreshTime?: Maybe<Scalars['String']>;
  relations?: Maybe<Array<Maybe<DetailedRelation>>>;
  sourceTableName: Scalars['String'];
};

export type DetailedNestedColumn = {
  __typename?: 'DetailedNestedColumn';
  columnPath: Array<Scalars['String']>;
  displayName: Scalars['String'];
  id: Scalars['Int'];
  properties?: Maybe<Scalars['JSON']>;
  referenceName: Scalars['String'];
  sourceColumnName: Scalars['String'];
  type?: Maybe<Scalars['String']>;
};

export type DetailedRelation = {
  __typename?: 'DetailedRelation';
  fromColumnId: Scalars['Int'];
  fromModelId: Scalars['Int'];
  name: Scalars['String'];
  properties: Scalars['JSON'];
  toColumnId: Scalars['Int'];
  toModelId: Scalars['Int'];
  type: RelationType;
};

export type DetailedThread = {
  __typename?: 'DetailedThread';
  id: Scalars['Int'];
  responses: Array<ThreadResponse>;
};

export type Diagram = {
  __typename?: 'Diagram';
  models: Array<Maybe<DiagramModel>>;
  views: Array<Maybe<DiagramView>>;
};

export type DiagramModel = {
  __typename?: 'DiagramModel';
  cached: Scalars['Boolean'];
  calculatedFields: Array<Maybe<DiagramModelField>>;
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  fields: Array<Maybe<DiagramModelField>>;
  id: Scalars['String'];
  modelId: Scalars['Int'];
  nodeType: NodeType;
  refSql?: Maybe<Scalars['String']>;
  referenceName: Scalars['String'];
  refreshTime?: Maybe<Scalars['String']>;
  relationFields: Array<Maybe<DiagramModelRelationField>>;
  sourceTableName: Scalars['String'];
};

export type DiagramModelField = {
  __typename?: 'DiagramModelField';
  aggregation?: Maybe<Scalars['String']>;
  columnId: Scalars['Int'];
  customExpression?: Maybe<Scalars['String']>;
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  expression?: Maybe<Scalars['String']>;
  id: Scalars['String'];
  isPrimaryKey: Scalars['Boolean'];
  lineage?: Maybe<Array<Scalars['Int']>>;
  nestedFields?: Maybe<Array<DiagramModelNestedField>>;
  nodeType: NodeType;
  referenceName: Scalars['String'];
  type: Scalars['String'];
};

export type DiagramModelNestedField = {
  __typename?: 'DiagramModelNestedField';
  columnPath: Array<Scalars['String']>;
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  id: Scalars['String'];
  nestedColumnId: Scalars['Int'];
  referenceName: Scalars['String'];
  type: Scalars['String'];
};

export type DiagramModelRelationField = {
  __typename?: 'DiagramModelRelationField';
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  fromColumnDisplayName: Scalars['String'];
  fromColumnId: Scalars['Int'];
  fromColumnName: Scalars['String'];
  fromModelDisplayName: Scalars['String'];
  fromModelId: Scalars['Int'];
  fromModelName: Scalars['String'];
  id: Scalars['String'];
  nodeType: NodeType;
  referenceName: Scalars['String'];
  relationId: Scalars['Int'];
  toColumnDisplayName: Scalars['String'];
  toColumnId: Scalars['Int'];
  toColumnName: Scalars['String'];
  toModelDisplayName: Scalars['String'];
  toModelId: Scalars['Int'];
  toModelName: Scalars['String'];
  type: RelationType;
};

export type DiagramView = {
  __typename?: 'DiagramView';
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  fields: Array<Maybe<DiagramViewField>>;
  id: Scalars['String'];
  nodeType: NodeType;
  referenceName: Scalars['String'];
  statement: Scalars['String'];
  viewId: Scalars['Int'];
};

export type DiagramViewField = {
  __typename?: 'DiagramViewField';
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  id: Scalars['String'];
  nodeType: NodeType;
  referenceName: Scalars['String'];
  type: Scalars['String'];
};

export type DimensionInput = {
  isCalculated: Scalars['Boolean'];
  name: Scalars['String'];
  notNull: Scalars['Boolean'];
  properties: Scalars['JSON'];
  type: Scalars['String'];
};

export enum DrillDownStatus {
  FAILED = 'FAILED',
  FETCHING = 'FETCHING',
  FINISHED = 'FINISHED',
  GENERATING = 'GENERATING',
  STOPPED = 'STOPPED'
}

export type Error = {
  __typename?: 'Error';
  code?: Maybe<Scalars['String']>;
  message?: Maybe<Scalars['String']>;
  shortMessage?: Maybe<Scalars['String']>;
  stacktrace?: Maybe<Array<Maybe<Scalars['String']>>>;
};

export enum ExpressionName {
  ABS = 'ABS',
  AVG = 'AVG',
  CAST_DATE = 'CAST_DATE',
  CAST_INT = 'CAST_INT',
  CAST_NUMERIC = 'CAST_NUMERIC',
  CAST_TEXT = 'CAST_TEXT',
  CAST_TIMESTAMP = 'CAST_TIMESTAMP',
  CBRT = 'CBRT',
  CEIL = 'CEIL',
  CEILING = 'CEILING',
  COUNT = 'COUNT',
  COUNT_DISTINCT = 'COUNT_DISTINCT',
  COUNT_IF = 'COUNT_IF',
  DATE_TRUNC_DAY = 'DATE_TRUNC_DAY',
  DATE_TRUNC_MONTH = 'DATE_TRUNC_MONTH',
  DATE_TRUNC_QUARTER = 'DATE_TRUNC_QUARTER',
  DATE_TRUNC_YEAR = 'DATE_TRUNC_YEAR',
  EXP = 'EXP',
  EXTRACT_DAY = 'EXTRACT_DAY',
  EXTRACT_DOW = 'EXTRACT_DOW',
  EXTRACT_HOUR = 'EXTRACT_HOUR',
  EXTRACT_MONTH = 'EXTRACT_MONTH',
  EXTRACT_QUARTER = 'EXTRACT_QUARTER',
  EXTRACT_WEEK = 'EXTRACT_WEEK',
  EXTRACT_YEAR = 'EXTRACT_YEAR',
  FLOOR = 'FLOOR',
  INITCAP = 'INITCAP',
  IS_NOT_NULL = 'IS_NOT_NULL',
  IS_NULL = 'IS_NULL',
  LENGTH = 'LENGTH',
  LN = 'LN',
  LOG10 = 'LOG10',
  LOWER = 'LOWER',
  LTRIM = 'LTRIM',
  MAX = 'MAX',
  MD5 = 'MD5',
  MIN = 'MIN',
  REVERSE = 'REVERSE',
  ROUND = 'ROUND',
  RTRIM = 'RTRIM',
  SIGN = 'SIGN',
  SQRT = 'SQRT',
  STDDEV = 'STDDEV',
  STRING_AGG = 'STRING_AGG',
  SUM = 'SUM',
  TRIM = 'TRIM',
  UPPER = 'UPPER',
  VARIANCE = 'VARIANCE'
}

export type FieldInfo = {
  __typename?: 'FieldInfo';
  displayName: Scalars['String'];
  expression?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  isCalculated: Scalars['Boolean'];
  nestedColumns?: Maybe<Array<NestedFieldInfo>>;
  notNull: Scalars['Boolean'];
  properties?: Maybe<Scalars['JSON']>;
  referenceName: Scalars['String'];
  sourceColumnName: Scalars['String'];
  type?: Maybe<Scalars['String']>;
};

export enum FullReportStatus {
  FAILED = 'FAILED',
  FETCHING = 'FETCHING',
  FINISHED = 'FINISHED',
  GENERATING = 'GENERATING',
  STOPPED = 'STOPPED'
}

export type GenerateCalculatedFieldExpressionInput = {
  description: Scalars['String'];
  modelId: Scalars['Int'];
};

export type GenerateCalculatedFieldExpressionResponse = {
  __typename?: 'GenerateCalculatedFieldExpressionResponse';
  expression: Scalars['String'];
  reason?: Maybe<Scalars['String']>;
};

export type GenerateForecastInput = {
  dateColumn: Scalars['String'];
  frequency?: InputMaybe<Scalars['String']>;
  models?: InputMaybe<Array<Scalars['String']>>;
  numSamples?: InputMaybe<Scalars['Int']>;
  periods?: InputMaybe<Scalars['Int']>;
  targetColumn: Scalars['String'];
  title?: InputMaybe<Scalars['String']>;
  trainSplit?: InputMaybe<Scalars['Float']>;
};

export type GeneratePivotSuggestionResponse = {
  __typename?: 'GeneratePivotSuggestionResponse';
  queryId: Scalars['String'];
};

export type GenerateQuestionInput = {
  sql: Scalars['String'];
};

export type GetMdlResult = {
  __typename?: 'GetMDLResult';
  hash: Scalars['String'];
  mdl?: Maybe<Scalars['String']>;
};

export type InstantRecommendedQuestionsInput = {
  previousQuestions?: InputMaybe<Array<Scalars['String']>>;
};

export type Instruction = {
  __typename?: 'Instruction';
  createdAt: Scalars['String'];
  id: Scalars['Int'];
  instruction: Scalars['String'];
  isDefault: Scalars['Boolean'];
  projectId: Scalars['Int'];
  questions: Array<Scalars['String']>;
  updatedAt: Scalars['String'];
};

export type InstructionWhereInput = {
  id: Scalars['Int'];
};

export type InviteUserInput = {
  email: Scalars['String'];
  fullName?: InputMaybe<Scalars['String']>;
  isAdmin?: InputMaybe<Scalars['Boolean']>;
  password: Scalars['String'];
};

export type ItemLayoutInput = {
  h: Scalars['Int'];
  itemId: Scalars['Int'];
  w: Scalars['Int'];
  x: Scalars['Int'];
  y: Scalars['Int'];
};

export type LearningRecord = {
  __typename?: 'LearningRecord';
  paths: Array<Scalars['String']>;
};

export type MdlModelSubmitInput = {
  columns: Array<Scalars['String']>;
  name: Scalars['String'];
};

export type ModelInfo = {
  __typename?: 'ModelInfo';
  cached: Scalars['Boolean'];
  calculatedFields: Array<Maybe<FieldInfo>>;
  description?: Maybe<Scalars['String']>;
  displayName: Scalars['String'];
  fields: Array<Maybe<FieldInfo>>;
  id: Scalars['Int'];
  primaryKey?: Maybe<Scalars['String']>;
  properties?: Maybe<Scalars['JSON']>;
  refSql?: Maybe<Scalars['String']>;
  referenceName: Scalars['String'];
  refreshTime?: Maybe<Scalars['String']>;
  sourceTableName: Scalars['String'];
};

export type ModelSet = {
  __typename?: 'ModelSet';
  catalog?: Maybe<Scalars['String']>;
  createdAt?: Maybe<Scalars['String']>;
  createdByUserId?: Maybe<Scalars['Int']>;
  dataSource?: Maybe<DataSourceRecord>;
  dataSourceId?: Maybe<Scalars['Int']>;
  displayName: Scalars['String'];
  id: Scalars['Int'];
  language?: Maybe<Scalars['String']>;
  schema?: Maybe<Scalars['String']>;
  updatedAt?: Maybe<Scalars['String']>;
};

export type ModelSetRestoreResult = {
  __typename?: 'ModelSetRestoreResult';
  columnsUpdated: Scalars['Int'];
  modelsUpdated: Scalars['Int'];
  relationsCreated: Scalars['Int'];
  relationsSkipped: Scalars['Int'];
  viewsCreated: Scalars['Int'];
  warnings: Array<Scalars['String']>;
};

export type ModelSetSnapshot = {
  __typename?: 'ModelSetSnapshot';
  deployHash: Scalars['String'];
  exportedAt: Scalars['String'];
  filename: Scalars['String'];
  modelCount: Scalars['Int'];
  projectDisplayName: Scalars['String'];
  projectId: Scalars['Int'];
  relationCount: Scalars['Int'];
  sizeBytes: Scalars['Int'];
  viewCount: Scalars['Int'];
};

export type ModelSetWhereInput = {
  id: Scalars['Int'];
};

export type ModelSubstituteInput = {
  sql: Scalars['DialectSQL'];
};

export type ModelSyncResponse = {
  __typename?: 'ModelSyncResponse';
  status: SyncStatus;
};

export type ModelWhereInput = {
  id: Scalars['Int'];
};

export type Mutation = {
  __typename?: 'Mutation';
  /** KDAPT: append more recommended questions to the project's existing batch (deduped by question text). */
  addProjectRecommendationQuestions: Scalars['Boolean'];
  adjustThreadResponse: ThreadResponse;
  adjustThreadResponseChart: ThreadResponse;
  /** Refine the current drill-down pivot config via a free-form hint. Calls /v1/drill-down-adjustments; on FINISHED overwrites drill_down_detail.pivotConfig. */
  adjustThreadResponseDrillDown: ThreadResponse;
  adjustThreadResponseNewChart: ThreadResponse;
  assignRole: ProjectMember;
  cancelAdjustmentTask: Scalars['Boolean'];
  cancelAskingTask: Scalars['Boolean'];
  /** Removes data_source rows that no Model references. Returns the number deleted. */
  cleanupOrphanedDataSources: Scalars['Int'];
  /** Pre-flight COUNT(*) on a thread response's SQL — used to drive the records-fetch progress bar. Returns { count: Int }. */
  countRecords: Scalars['JSON'];
  createAskingTask: Task;
  createCalculatedField: Scalars['JSON'];
  createDashboardItem: DashboardItem;
  createDataSource: DataSourceRecord;
  createInstantRecommendedQuestions: Task;
  createInstruction: Instruction;
  createModel: Scalars['JSON'];
  createModelSet: ModelSet;
  createRelation: Scalars['JSON'];
  createReportTemplate: ReportTemplate;
  createSavedDrillDown: SavedDrillDown;
  createSavedFullReport: SavedFullReport;
  createSavedReport: SavedReport;
  createSqlPair: SqlPair;
  createThread: Thread;
  createThreadResponse: ThreadResponse;
  createView: ViewInfo;
  deleteCalculatedField: Scalars['Boolean'];
  deleteDashboardItem: Scalars['Boolean'];
  deleteDataSource: Scalars['Boolean'];
  deleteInstruction: Scalars['Boolean'];
  deleteModel: Scalars['Boolean'];
  deleteModelSet: Scalars['Boolean'];
  deleteModelSetSnapshot: Scalars['Boolean'];
  deleteRelation: Scalars['Boolean'];
  deleteReportTemplate: Scalars['Boolean'];
  deleteSavedDrillDown: Scalars['Boolean'];
  deleteSavedFullReport: Scalars['Boolean'];
  deleteSavedReport: Scalars['Boolean'];
  deleteSqlPair: Scalars['Boolean'];
  deleteThread: Scalars['Boolean'];
  deleteUser: Scalars['Boolean'];
  deleteView: Scalars['Boolean'];
  deploy: Scalars['JSON'];
  duplicateReportTemplate: ReportTemplate;
  /** Fetch all rows for a thread response's SQL (no 500-row preview cap). Used by the Full Report tab. Same shape as previewData. */
  fullRecords: Scalars['JSON'];
  generateCalculatedFieldExpression: GenerateCalculatedFieldExpressionResponse;
  /** Kick off an AI pivot-layout suggestion for the given thread response. Returns a queryId the client polls via pivotSuggestionResult. */
  generatePivotSuggestion: GeneratePivotSuggestionResponse;
  generateProjectRecommendationQuestions: Scalars['Boolean'];
  generateQuestion: Scalars['String'];
  generateThreadRecommendationQuestions: Scalars['Boolean'];
  generateThreadResponseAnswer: ThreadResponse;
  generateThreadResponseBreakdown: ThreadResponse;
  generateThreadResponseChart: ThreadResponse;
  /** Kick off the Drill Down AI suggestion (reuses /v1/pivot-suggestions). Persists into thread_response.drill_down_detail. */
  generateThreadResponseDrillDown: ThreadResponse;
  generateThreadResponseForecast: ThreadResponse;
  /** Kick off the Full Report pipeline against all rows. Persists results into thread_response.full_report_detail. */
  generateThreadResponseFullReport: ThreadResponse;
  generateThreadResponseNewChart: ThreadResponse;
  inviteUser: AuthUser;
  login: AuthLoginResult;
  logout: Scalars['Boolean'];
  modelSubstitute: Scalars['String'];
  previewBreakdownData: Scalars['JSON'];
  previewData: Scalars['JSON'];
  previewItemSQL: PreviewItemResponse;
  previewModelData: Scalars['JSON'];
  previewSql: Scalars['JSON'];
  previewViewData: Scalars['JSON'];
  refreshThreadCache: ThreadResponse;
  removeRole: Scalars['Boolean'];
  renameModelSet: ModelSet;
  rerunAdjustmentTask: Scalars['Boolean'];
  rerunAskingTask: Task;
  resetCurrentProject: Scalars['Boolean'];
  resolveSchemaChange: Scalars['Boolean'];
  restoreModelSetFromSnapshot: ModelSetRestoreResult;
  /** Seed a FINISHED drill_down_detail from a saved drill-down's pivot config + drill stack (no AI call). Used when opening a saved drill-down so the LLM pivot-suggestion pipeline is not re-run. */
  restoreThreadResponseDrillDown: ThreadResponse;
  saveDataSource: DataSource;
  saveLearningRecord: LearningRecord;
  saveRelations: Scalars['JSON'];
  saveTables: Scalars['JSON'];
  setActiveModelSet?: Maybe<ModelSet>;
  setDashboardSchedule: Dashboard;
  setThreadSettings: ThreadSettings;
  signup: AuthUser;
  startSampleDataset: Scalars['JSON'];
  triggerDataSourceDetection: Scalars['Boolean'];
  updateCalculatedField: Scalars['JSON'];
  updateCurrentProject: Scalars['Boolean'];
  updateDashboardItem: DashboardItem;
  updateDashboardItemLayouts: Array<DashboardItem>;
  updateDataSource: DataSource;
  updateDataSourceCredentials: DataSourceRecord;
  updateInstruction: Instruction;
  updateModel: Scalars['JSON'];
  updateModelMetadata: Scalars['Boolean'];
  updateRelation: Scalars['JSON'];
  updateReportTemplate: ReportTemplate;
  updateSavedDrillDown: SavedDrillDown;
  updateSavedFullReport: SavedFullReport;
  updateSavedReport: SavedReport;
  updateSqlPair: SqlPair;
  updateThread: Thread;
  updateThreadResponse: ThreadResponse;
  /** Persist a user-edited pivot config + drill stack (no AI call). Used when the user edits the config panel or pushes/pops the drill stack. */
  updateThreadResponseDrillDownConfig: ThreadResponse;
  updateViewMetadata: Scalars['Boolean'];
  uploadModelSetSnapshot: ModelSetSnapshot;
  validateCalculatedField: CalculatedFieldValidationResponse;
  validateView: ViewValidationResponse;
};


export type MutationAdjustThreadResponseArgs = {
  data: AdjustThreadResponseInput;
  responseId: Scalars['Int'];
};


export type MutationAdjustThreadResponseChartArgs = {
  data: AdjustThreadResponseChartInput;
  responseId: Scalars['Int'];
};


export type MutationAdjustThreadResponseDrillDownArgs = {
  data: AdjustDrillDownInput;
  responseId: Scalars['Int'];
};


export type MutationAdjustThreadResponseNewChartArgs = {
  data: AdjustThreadResponseChartInput;
  responseId: Scalars['Int'];
};


export type MutationAssignRoleArgs = {
  data: AssignRoleInput;
};


export type MutationCancelAdjustmentTaskArgs = {
  taskId: Scalars['String'];
};


export type MutationCancelAskingTaskArgs = {
  taskId: Scalars['String'];
};


export type MutationCountRecordsArgs = {
  responseId: Scalars['Int'];
};


export type MutationCreateAskingTaskArgs = {
  data: AskingTaskInput;
};


export type MutationCreateCalculatedFieldArgs = {
  data: CreateCalculatedFieldInput;
};


export type MutationCreateDashboardItemArgs = {
  data: CreateDashboardItemInput;
};


export type MutationCreateDataSourceArgs = {
  data: CreateDataSourceInput;
};


export type MutationCreateInstantRecommendedQuestionsArgs = {
  data: InstantRecommendedQuestionsInput;
};


export type MutationCreateInstructionArgs = {
  data: CreateInstructionInput;
};


export type MutationCreateModelArgs = {
  data: CreateModelInput;
};


export type MutationCreateModelSetArgs = {
  data: CreateModelSetInput;
};


export type MutationCreateRelationArgs = {
  data: RelationInput;
};


export type MutationCreateReportTemplateArgs = {
  data: CreateReportTemplateInput;
};


export type MutationCreateSavedDrillDownArgs = {
  data: CreateSavedDrillDownInput;
};


export type MutationCreateSavedFullReportArgs = {
  data: CreateSavedFullReportInput;
};


export type MutationCreateSavedReportArgs = {
  data: CreateSavedReportInput;
};


export type MutationCreateSqlPairArgs = {
  data: CreateSqlPairInput;
};


export type MutationCreateThreadArgs = {
  data: CreateThreadInput;
};


export type MutationCreateThreadResponseArgs = {
  data: CreateThreadResponseInput;
  threadId: Scalars['Int'];
};


export type MutationCreateViewArgs = {
  data: CreateViewInput;
};


export type MutationDeleteCalculatedFieldArgs = {
  where?: InputMaybe<UpdateCalculatedFieldWhere>;
};


export type MutationDeleteDashboardItemArgs = {
  where: DashboardItemWhereInput;
};


export type MutationDeleteDataSourceArgs = {
  where: DataSourceWhereInput;
};


export type MutationDeleteInstructionArgs = {
  where: InstructionWhereInput;
};


export type MutationDeleteModelArgs = {
  where: ModelWhereInput;
};


export type MutationDeleteModelSetArgs = {
  where: ModelSetWhereInput;
};


export type MutationDeleteModelSetSnapshotArgs = {
  filename: Scalars['String'];
};


export type MutationDeleteRelationArgs = {
  where: WhereIdInput;
};


export type MutationDeleteReportTemplateArgs = {
  where: ReportTemplateWhereInput;
};


export type MutationDeleteSavedDrillDownArgs = {
  where: SavedDrillDownWhereInput;
};


export type MutationDeleteSavedFullReportArgs = {
  where: SavedFullReportWhereInput;
};


export type MutationDeleteSavedReportArgs = {
  where: SavedReportWhereInput;
};


export type MutationDeleteSqlPairArgs = {
  where: SqlPairWhereUniqueInput;
};


export type MutationDeleteThreadArgs = {
  where: ThreadUniqueWhereInput;
};


export type MutationDeleteUserArgs = {
  where: UserWhereInput;
};


export type MutationDeleteViewArgs = {
  where: ViewWhereUniqueInput;
};


export type MutationDeployArgs = {
  force?: InputMaybe<Scalars['Boolean']>;
};


export type MutationDuplicateReportTemplateArgs = {
  where: ReportTemplateWhereInput;
};


export type MutationFullRecordsArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateCalculatedFieldExpressionArgs = {
  data: GenerateCalculatedFieldExpressionInput;
};


export type MutationGeneratePivotSuggestionArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateQuestionArgs = {
  data: GenerateQuestionInput;
};


export type MutationGenerateThreadRecommendationQuestionsArgs = {
  threadId: Scalars['Int'];
};


export type MutationGenerateThreadResponseAnswerArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateThreadResponseBreakdownArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateThreadResponseChartArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateThreadResponseDrillDownArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateThreadResponseForecastArgs = {
  data: GenerateForecastInput;
  responseId: Scalars['Int'];
};


export type MutationGenerateThreadResponseFullReportArgs = {
  responseId: Scalars['Int'];
};


export type MutationGenerateThreadResponseNewChartArgs = {
  responseId: Scalars['Int'];
};


export type MutationInviteUserArgs = {
  data: InviteUserInput;
};


export type MutationLoginArgs = {
  data: AuthLoginInput;
};


export type MutationModelSubstituteArgs = {
  data: ModelSubstituteInput;
};


export type MutationPreviewBreakdownDataArgs = {
  where: PreviewDataInput;
};


export type MutationPreviewDataArgs = {
  where: PreviewDataInput;
};


export type MutationPreviewItemSqlArgs = {
  data: PreviewItemSqlInput;
};


export type MutationPreviewModelDataArgs = {
  where: WhereIdInput;
};


export type MutationPreviewSqlArgs = {
  data?: InputMaybe<PreviewSqlDataInput>;
};


export type MutationPreviewViewDataArgs = {
  where: PreviewViewDataInput;
};


export type MutationRefreshThreadCacheArgs = {
  threadId: Scalars['Int'];
};


export type MutationRemoveRoleArgs = {
  where: RemoveRoleWhereInput;
};


export type MutationRenameModelSetArgs = {
  data: RenameModelSetInput;
  where: ModelSetWhereInput;
};


export type MutationRerunAdjustmentTaskArgs = {
  responseId: Scalars['Int'];
};


export type MutationRerunAskingTaskArgs = {
  responseId: Scalars['Int'];
};


export type MutationResolveSchemaChangeArgs = {
  where: ResolveSchemaChangeWhereInput;
};


export type MutationRestoreModelSetFromSnapshotArgs = {
  data: RestoreModelSetSnapshotInput;
};


export type MutationRestoreThreadResponseDrillDownArgs = {
  drillStack?: InputMaybe<Scalars['JSON']>;
  pivotConfig: Scalars['JSON'];
  responseId: Scalars['Int'];
};


export type MutationSaveDataSourceArgs = {
  data: DataSourceInput;
};


export type MutationSaveLearningRecordArgs = {
  data: SaveLearningRecordInput;
};


export type MutationSaveRelationsArgs = {
  data: SaveRelationInput;
};


export type MutationSaveTablesArgs = {
  data: SaveTablesInput;
};


export type MutationSetActiveModelSetArgs = {
  id: Scalars['Int'];
};


export type MutationSetDashboardScheduleArgs = {
  data: SetDashboardScheduleInput;
};


export type MutationSetThreadSettingsArgs = {
  data: UpdateThreadSettingsInput;
  threadId: Scalars['Int'];
};


export type MutationSignupArgs = {
  data: AuthSignupInput;
};


export type MutationStartSampleDatasetArgs = {
  data: SampleDatasetInput;
};


export type MutationUpdateCalculatedFieldArgs = {
  data: UpdateCalculatedFieldInput;
  where: UpdateCalculatedFieldWhere;
};


export type MutationUpdateCurrentProjectArgs = {
  data: UpdateCurrentProjectInput;
};


export type MutationUpdateDashboardItemArgs = {
  data: UpdateDashboardItemInput;
  where: DashboardItemWhereInput;
};


export type MutationUpdateDashboardItemLayoutsArgs = {
  data: UpdateDashboardItemLayoutsInput;
};


export type MutationUpdateDataSourceArgs = {
  data: UpdateDataSourceInput;
};


export type MutationUpdateDataSourceCredentialsArgs = {
  data: UpdateDataSourceInput;
  where: DataSourceWhereInput;
};


export type MutationUpdateInstructionArgs = {
  data: UpdateInstructionInput;
  where: InstructionWhereInput;
};


export type MutationUpdateModelArgs = {
  data: UpdateModelInput;
  where: ModelWhereInput;
};


export type MutationUpdateModelMetadataArgs = {
  data: UpdateModelMetadataInput;
  where: ModelWhereInput;
};


export type MutationUpdateRelationArgs = {
  data: UpdateRelationInput;
  where: WhereIdInput;
};


export type MutationUpdateReportTemplateArgs = {
  data: UpdateReportTemplateInput;
  where: ReportTemplateWhereInput;
};


export type MutationUpdateSavedDrillDownArgs = {
  data: UpdateSavedDrillDownInput;
  where: SavedDrillDownWhereInput;
};


export type MutationUpdateSavedFullReportArgs = {
  data: UpdateSavedFullReportInput;
  where: SavedFullReportWhereInput;
};


export type MutationUpdateSavedReportArgs = {
  data: UpdateSavedReportInput;
  where: SavedReportWhereInput;
};


export type MutationUpdateSqlPairArgs = {
  data: UpdateSqlPairInput;
  where: SqlPairWhereUniqueInput;
};


export type MutationUpdateThreadArgs = {
  data: UpdateThreadInput;
  where: ThreadUniqueWhereInput;
};


export type MutationUpdateThreadResponseArgs = {
  data: UpdateThreadResponseInput;
  where: ThreadResponseUniqueWhereInput;
};


export type MutationUpdateThreadResponseDrillDownConfigArgs = {
  drillStack?: InputMaybe<Scalars['JSON']>;
  pivotConfig: Scalars['JSON'];
  responseId: Scalars['Int'];
};


export type MutationUpdateViewMetadataArgs = {
  data: UpdateViewMetadataInput;
  where: ViewWhereUniqueInput;
};


export type MutationUploadModelSetSnapshotArgs = {
  data: UploadModelSetSnapshotInput;
};


export type MutationValidateCalculatedFieldArgs = {
  data: ValidateCalculatedFieldInput;
};


export type MutationValidateViewArgs = {
  data: ValidateViewInput;
};

export type NestedFieldInfo = {
  __typename?: 'NestedFieldInfo';
  columnPath: Array<Scalars['String']>;
  displayName: Scalars['String'];
  id: Scalars['Int'];
  properties: Scalars['JSON'];
  referenceName: Scalars['String'];
  sourceColumnName: Scalars['String'];
  type: Scalars['String'];
};

export enum NodeType {
  CALCULATED_FIELD = 'CALCULATED_FIELD',
  FIELD = 'FIELD',
  METRIC = 'METRIC',
  MODEL = 'MODEL',
  RELATION = 'RELATION',
  VIEW = 'VIEW'
}

export enum OnboardingStatus {
  DATASOURCE_SAVED = 'DATASOURCE_SAVED',
  NOT_STARTED = 'NOT_STARTED',
  ONBOARDING_FINISHED = 'ONBOARDING_FINISHED',
  WITH_SAMPLE_DATASET = 'WITH_SAMPLE_DATASET'
}

export type OnboardingStatusResponse = {
  __typename?: 'OnboardingStatusResponse';
  status?: Maybe<OnboardingStatus>;
};

export type PivotSuggestionPayload = {
  __typename?: 'PivotSuggestionPayload';
  cols: Array<Scalars['String']>;
  description: Scalars['String'];
  reasoning: Scalars['String'];
  rows: Array<Scalars['String']>;
  totals: PivotSuggestionTotals;
  values: Array<PivotSuggestionValue>;
};

export type PivotSuggestionResult = {
  __typename?: 'PivotSuggestionResult';
  error?: Maybe<Error>;
  response?: Maybe<PivotSuggestionPayload>;
  status: PivotSuggestionStatus;
};

export enum PivotSuggestionStatus {
  FAILED = 'FAILED',
  FETCHING = 'FETCHING',
  FINISHED = 'FINISHED',
  GENERATING = 'GENERATING',
  STOPPED = 'STOPPED'
}

export type PivotSuggestionTotals = {
  __typename?: 'PivotSuggestionTotals';
  colGrandTotals: Scalars['Boolean'];
  colSubTotals: Scalars['Boolean'];
  rowGrandTotals: Scalars['Boolean'];
  rowSubTotals: Scalars['Boolean'];
};

/** AI-suggested pivot layout returned by generatePivotSuggestion / pivotSuggestionResult. */
export type PivotSuggestionValue = {
  __typename?: 'PivotSuggestionValue';
  aggregation: Scalars['String'];
  field: Scalars['String'];
};

export type PreviewDataInput = {
  limit?: InputMaybe<Scalars['Int']>;
  responseId: Scalars['Int'];
  stepIndex?: InputMaybe<Scalars['Int']>;
};

export type PreviewItemResponse = {
  __typename?: 'PreviewItemResponse';
  cacheCreatedAt?: Maybe<Scalars['String']>;
  cacheHit: Scalars['Boolean'];
  cacheOverrodeAt?: Maybe<Scalars['String']>;
  data: Scalars['JSON'];
  override: Scalars['Boolean'];
};

export type PreviewItemSqlInput = {
  itemId: Scalars['Int'];
  limit?: InputMaybe<Scalars['Int']>;
  refresh?: InputMaybe<Scalars['Boolean']>;
};

export type PreviewSqlDataInput = {
  dryRun?: InputMaybe<Scalars['Boolean']>;
  limit?: InputMaybe<Scalars['Int']>;
  projectId?: InputMaybe<Scalars['String']>;
  sql: Scalars['String'];
};

export type PreviewViewDataInput = {
  id: Scalars['Int'];
  limit?: InputMaybe<Scalars['Int']>;
};

export enum ProjectLanguage {
  AR = 'AR',
  DE = 'DE',
  EN = 'EN',
  ES = 'ES',
  FA_IR = 'FA_IR',
  FR = 'FR',
  IT = 'IT',
  JA = 'JA',
  KO = 'KO',
  NL = 'NL',
  PT = 'PT',
  RU = 'RU',
  ZH_CN = 'ZH_CN',
  ZH_TW = 'ZH_TW'
}

export type ProjectMember = {
  __typename?: 'ProjectMember';
  id: Scalars['Int'];
  projectId: Scalars['Int'];
  roleId: Scalars['Int'];
  roleName: Scalars['String'];
  userId: Scalars['Int'];
};

export type Query = {
  __typename?: 'Query';
  activeModelSet?: Maybe<ModelSet>;
  adjustmentTask?: Maybe<AdjustmentTask>;
  apiHistory: ApiHistoryPaginatedResponse;
  askingTask?: Maybe<AskingTask>;
  autoGenerateRelation: Array<RecommendRelations>;
  dashboard: DetailedDashboard;
  dashboardItems: Array<DashboardItem>;
  dataSource?: Maybe<DataSourceRecord>;
  diagram: Diagram;
  getMDL: GetMdlResult;
  getProjectRecommendationQuestions: RecommendedQuestionsTask;
  getThreadRecommendationQuestions: RecommendedQuestionsTask;
  instantRecommendedQuestions: RecommendedQuestionsTask;
  instructions: Array<Maybe<Instruction>>;
  learningRecord: LearningRecord;
  listDataSourceTables: Array<CompactTable>;
  listDataSources: Array<DataSourceRecord>;
  listModelSetSnapshots: Array<ModelSetSnapshot>;
  listModelSets: Array<ModelSet>;
  listModels: Array<ModelInfo>;
  listProjectMembers: Array<ProjectMember>;
  listRoles: Array<Role>;
  listUsers: Array<UserWithRoles>;
  listViews: Array<ViewInfo>;
  me?: Maybe<AuthUser>;
  model: DetailedModel;
  modelSet?: Maybe<ModelSet>;
  modelSync: ModelSyncResponse;
  nativeSql: Scalars['String'];
  onboardingStatus: OnboardingStatusResponse;
  /** Poll for the AI pivot-layout suggestion result. status FINISHED → response is populated; FAILED → error is populated. */
  pivotSuggestionResult: PivotSuggestionResult;
  reportTemplate: ReportTemplate;
  reportTemplates: Array<ReportTemplate>;
  savedDrillDown: SavedDrillDown;
  savedDrillDowns: Array<SavedDrillDown>;
  savedFullReport: SavedFullReport;
  savedFullReports: Array<SavedFullReport>;
  savedReport: SavedReport;
  savedReports: Array<SavedReport>;
  schemaChange: SchemaChange;
  settings: Settings;
  sqlPairs: Array<Maybe<SqlPair>>;
  suggestedQuestions: SuggestedQuestionResponse;
  thread: DetailedThread;
  threadResponse: ThreadResponse;
  threadSettings?: Maybe<ThreadSettings>;
  threads: Array<Thread>;
  view: ViewInfo;
};


export type QueryAdjustmentTaskArgs = {
  taskId: Scalars['String'];
};


export type QueryApiHistoryArgs = {
  filter?: InputMaybe<ApiHistoryFilterInput>;
  pagination: ApiHistoryPaginationInput;
};


export type QueryAskingTaskArgs = {
  taskId: Scalars['String'];
};


export type QueryDataSourceArgs = {
  id: Scalars['Int'];
};


export type QueryGetMdlArgs = {
  hash: Scalars['String'];
};


export type QueryGetThreadRecommendationQuestionsArgs = {
  threadId: Scalars['Int'];
};


export type QueryInstantRecommendedQuestionsArgs = {
  taskId: Scalars['String'];
};


export type QueryListModelSetSnapshotsArgs = {
  projectId?: InputMaybe<Scalars['Int']>;
};


export type QueryListProjectMembersArgs = {
  projectId: Scalars['Int'];
};


export type QueryModelArgs = {
  where: ModelWhereInput;
};


export type QueryModelSetArgs = {
  id: Scalars['Int'];
};


export type QueryNativeSqlArgs = {
  responseId: Scalars['Int'];
};


export type QueryPivotSuggestionResultArgs = {
  queryId: Scalars['String'];
};


export type QueryReportTemplateArgs = {
  where: ReportTemplateWhereInput;
};


export type QuerySavedDrillDownArgs = {
  where: SavedDrillDownWhereInput;
};


export type QuerySavedFullReportArgs = {
  where: SavedFullReportWhereInput;
};


export type QuerySavedReportArgs = {
  where: SavedReportWhereInput;
};


export type QueryThreadArgs = {
  threadId: Scalars['Int'];
};


export type QueryThreadResponseArgs = {
  responseId: Scalars['Int'];
};


export type QueryThreadSettingsArgs = {
  threadId: Scalars['Int'];
};


export type QueryViewArgs = {
  where: ViewWhereUniqueInput;
};

export type RecommendRelations = {
  __typename?: 'RecommendRelations';
  displayName: Scalars['String'];
  id: Scalars['Int'];
  referenceName: Scalars['String'];
  relations: Array<Maybe<Relation>>;
};

export type RecommendedQuestionsTask = {
  __typename?: 'RecommendedQuestionsTask';
  error?: Maybe<Error>;
  questions: Array<ResultQuestion>;
  status: RecommendedQuestionsTaskStatus;
};

export enum RecommendedQuestionsTaskStatus {
  FAILED = 'FAILED',
  FINISHED = 'FINISHED',
  GENERATING = 'GENERATING',
  NOT_STARTED = 'NOT_STARTED'
}

export enum RedshiftConnectionType {
  redshift = 'redshift',
  redshift_iam = 'redshift_iam'
}

export type Relation = {
  __typename?: 'Relation';
  fromColumnId: Scalars['Int'];
  fromColumnReferenceName: Scalars['String'];
  fromModelId: Scalars['Int'];
  fromModelReferenceName: Scalars['String'];
  name: Scalars['String'];
  toColumnId: Scalars['Int'];
  toColumnReferenceName: Scalars['String'];
  toModelId: Scalars['Int'];
  toModelReferenceName: Scalars['String'];
  type: RelationType;
};

export type RelationInput = {
  fromColumnId: Scalars['Int'];
  fromModelId: Scalars['Int'];
  toColumnId: Scalars['Int'];
  toModelId: Scalars['Int'];
  type: RelationType;
};

export enum RelationType {
  MANY_TO_ONE = 'MANY_TO_ONE',
  ONE_TO_MANY = 'ONE_TO_MANY',
  ONE_TO_ONE = 'ONE_TO_ONE'
}

export type RemoveRoleWhereInput = {
  projectId: Scalars['Int'];
  userId: Scalars['Int'];
};

export type RenameModelSetInput = {
  displayName: Scalars['String'];
};

export type ReportTemplate = {
  __typename?: 'ReportTemplate';
  config: Scalars['JSON'];
  createdAt?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  isBuiltIn: Scalars['Boolean'];
  name: Scalars['String'];
  projectId: Scalars['Int'];
  updatedAt?: Maybe<Scalars['String']>;
};

export type ReportTemplateWhereInput = {
  id: Scalars['Int'];
};

export type ResolveSchemaChangeWhereInput = {
  type: SchemaChangeType;
};

export type RestoreModelSetSnapshotInput = {
  filename: Scalars['String'];
  targetProjectId: Scalars['Int'];
};

export type ResultCandidate = {
  __typename?: 'ResultCandidate';
  sql: Scalars['String'];
  sqlPair?: Maybe<SqlPair>;
  type: ResultCandidateType;
  view?: Maybe<ViewInfo>;
};

export enum ResultCandidateType {
  LLM = 'LLM',
  SQL_PAIR = 'SQL_PAIR',
  VIEW = 'VIEW'
}

export type ResultQuestion = {
  __typename?: 'ResultQuestion';
  category: Scalars['String'];
  question: Scalars['String'];
  sql: Scalars['String'];
};

export type Role = {
  __typename?: 'Role';
  description?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  isBuiltIn: Scalars['Boolean'];
  name: Scalars['String'];
};

export type SampleDatasetInput = {
  name: SampleDatasetName;
};

export enum SampleDatasetName {
  ECOMMERCE = 'ECOMMERCE',
  HR = 'HR',
  MUSIC = 'MUSIC',
  NBA = 'NBA'
}

export type SaveLearningRecordInput = {
  path: Scalars['String'];
};

export type SaveRelationInput = {
  relations: Array<InputMaybe<RelationInput>>;
};

export type SaveTablesInput = {
  tables: Array<Scalars['String']>;
};

/** Saved snapshot of a drill-down. The source SQL lives on the linked thread_response; AI pivot suggestion is regenerated on each recall, but the saved pivotConfig + drillStack are applied on top. */
export type SavedDrillDown = {
  __typename?: 'SavedDrillDown';
  createdAt: Scalars['String'];
  description?: Maybe<Scalars['String']>;
  /** [{ dimensionKey, filterValue, label }] — applied on recall to restore the drill path. */
  drillStack?: Maybe<Scalars['JSON']>;
  id: Scalars['Int'];
  name: Scalars['String'];
  /** { rows, cols, values: [{field, aggregation}], totals } — applied on recall to override AI suggestedPivotConfig. */
  pivotConfig: Scalars['JSON'];
  projectId: Scalars['Int'];
  /** User's saved rows-per-page; null = use renderer default. */
  rowsPerPage?: Maybe<Scalars['Int']>;
  threadResponseId: Scalars['Int'];
  updatedAt: Scalars['String'];
};

export type SavedDrillDownWhereInput = {
  id: Scalars['Int'];
};

export type SavedFullReport = {
  __typename?: 'SavedFullReport';
  createdAt: Scalars['String'];
  description?: Maybe<Scalars['String']>;
  /** { groupBy: string[], subtotalColumns: string[] } — applied on recall to override AI suggested_groupings. */
  groupByConfig?: Maybe<Scalars['JSON']>;
  id: Scalars['Int'];
  name: Scalars['String'];
  projectId: Scalars['Int'];
  /** User's saved rows-per-page; null = use renderer default. */
  rowsPerPage?: Maybe<Scalars['Int']>;
  threadResponseId: Scalars['Int'];
  updatedAt: Scalars['String'];
};

export type SavedFullReportWhereInput = {
  id: Scalars['Int'];
};

export type SavedReport = {
  __typename?: 'SavedReport';
  createdAt: Scalars['String'];
  description?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  name: Scalars['String'];
  projectId: Scalars['Int'];
  template?: Maybe<ReportTemplate>;
  templateId: Scalars['Int'];
  threadResponseId: Scalars['Int'];
  updatedAt: Scalars['String'];
};

export type SavedReportWhereInput = {
  id: Scalars['Int'];
};

export enum ScheduleFrequencyEnum {
  CUSTOM = 'CUSTOM',
  DAILY = 'DAILY',
  NEVER = 'NEVER',
  WEEKLY = 'WEEKLY'
}

export type SchemaChange = {
  __typename?: 'SchemaChange';
  deletedColumns?: Maybe<Array<DetailedChangeTable>>;
  deletedTables?: Maybe<Array<DetailedChangeTable>>;
  lastSchemaChangeTime?: Maybe<Scalars['String']>;
  modifiedColumns?: Maybe<Array<DetailedChangeTable>>;
};

export enum SchemaChangeType {
  DELETED_COLUMNS = 'DELETED_COLUMNS',
  DELETED_TABLES = 'DELETED_TABLES',
  MODIFIED_COLUMNS = 'MODIFIED_COLUMNS'
}

export type SetDashboardScheduleData = {
  cron?: InputMaybe<Scalars['String']>;
  day?: InputMaybe<CacheScheduleDayEnum>;
  frequency: ScheduleFrequencyEnum;
  hour?: InputMaybe<Scalars['Int']>;
  minute?: InputMaybe<Scalars['Int']>;
  timezone?: InputMaybe<Scalars['String']>;
};

export type SetDashboardScheduleInput = {
  cacheEnabled: Scalars['Boolean'];
  schedule?: InputMaybe<SetDashboardScheduleData>;
};

export type Settings = {
  __typename?: 'Settings';
  dataSource: DataSource;
  language: ProjectLanguage;
  productVersion: Scalars['String'];
};

export type SimpleMeasureInput = {
  isCalculated: Scalars['Boolean'];
  name: Scalars['String'];
  notNull: Scalars['Boolean'];
  properties: Scalars['JSON'];
  type: Scalars['String'];
};

export type SqlPair = {
  __typename?: 'SqlPair';
  createdAt?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  projectId: Scalars['Int'];
  question: Scalars['String'];
  sql: Scalars['String'];
  updatedAt?: Maybe<Scalars['String']>;
};

export type SqlPairWhereUniqueInput = {
  id: Scalars['Int'];
};

export type SuggestedQuestion = {
  __typename?: 'SuggestedQuestion';
  label: Scalars['String'];
  question: Scalars['String'];
};

export type SuggestedQuestionResponse = {
  __typename?: 'SuggestedQuestionResponse';
  questions: Array<Maybe<SuggestedQuestion>>;
};

export enum SyncStatus {
  IN_PROGRESS = 'IN_PROGRESS',
  SYNCRONIZED = 'SYNCRONIZED',
  UNSYNCRONIZED = 'UNSYNCRONIZED'
}

export type Task = {
  __typename?: 'Task';
  id: Scalars['String'];
};

export type Thread = {
  __typename?: 'Thread';
  id: Scalars['Int'];
  settings?: Maybe<ThreadSettings>;
  summary: Scalars['String'];
};

export type ThreadResponse = {
  __typename?: 'ThreadResponse';
  adjustment?: Maybe<ThreadResponseAdjustment>;
  adjustmentTask?: Maybe<AdjustmentTask>;
  answerDetail?: Maybe<ThreadResponseAnswerDetail>;
  askingTask?: Maybe<AskingTask>;
  breakdownDetail?: Maybe<ThreadResponseBreakdownDetail>;
  chartDetail?: Maybe<ThreadResponseChartDetail>;
  drillDownDetail?: Maybe<ThreadResponseDrillDownDetail>;
  forecastDetail?: Maybe<ThreadResponseForecastDetail>;
  fullReportDetail?: Maybe<ThreadResponseFullReportDetail>;
  id: Scalars['Int'];
  newChartDetail?: Maybe<ThreadResponseChartDetail>;
  question: Scalars['String'];
  sql?: Maybe<Scalars['String']>;
  threadId: Scalars['Int'];
  view?: Maybe<ViewInfo>;
};

export type ThreadResponseAdjustment = {
  __typename?: 'ThreadResponseAdjustment';
  payload?: Maybe<Scalars['JSON']>;
  type: ThreadResponseAdjustmentType;
};

export enum ThreadResponseAdjustmentType {
  APPLY_SQL = 'APPLY_SQL',
  REASONING = 'REASONING'
}

export type ThreadResponseAnswerDetail = {
  __typename?: 'ThreadResponseAnswerDetail';
  content?: Maybe<Scalars['String']>;
  error?: Maybe<Error>;
  numRowsUsedInLLM?: Maybe<Scalars['Int']>;
  queryId?: Maybe<Scalars['String']>;
  status?: Maybe<ThreadResponseAnswerStatus>;
};

export enum ThreadResponseAnswerStatus {
  FAILED = 'FAILED',
  FETCHING_DATA = 'FETCHING_DATA',
  FINISHED = 'FINISHED',
  INTERRUPTED = 'INTERRUPTED',
  NOT_STARTED = 'NOT_STARTED',
  PREPROCESSING = 'PREPROCESSING',
  STREAMING = 'STREAMING'
}

export type ThreadResponseBreakdownDetail = {
  __typename?: 'ThreadResponseBreakdownDetail';
  description?: Maybe<Scalars['String']>;
  error?: Maybe<Error>;
  queryId?: Maybe<Scalars['String']>;
  status: AskingTaskStatus;
  steps?: Maybe<Array<DetailStep>>;
};

export type ThreadResponseChartDetail = {
  __typename?: 'ThreadResponseChartDetail';
  adjustment?: Maybe<Scalars['Boolean']>;
  chartSchema?: Maybe<Scalars['JSON']>;
  chartType?: Maybe<ChartType>;
  description?: Maybe<Scalars['String']>;
  error?: Maybe<Error>;
  queryId?: Maybe<Scalars['String']>;
  status: ChartTaskStatus;
};

/** AI-suggested pivot layout + user-edited pivot state + drill stack for the Drill Down tab. Initial AI suggestion is produced by /v1/pivot-suggestions; refinements use /v1/drill-down-adjustments. */
export type ThreadResponseDrillDownDetail = {
  __typename?: 'ThreadResponseDrillDownDetail';
  /** Compact aggregate summary the AI was given (per-column stats, etc.). */
  aggregatesSummary?: Maybe<Scalars['JSON']>;
  /** 1-2 sentence AI summary of what the pivot displays. */
  description?: Maybe<Scalars['String']>;
  /** Drill stack: [{ dimensionKey, filterValue, label }] applied as predicates before pivoting. */
  drillStack?: Maybe<Scalars['JSON']>;
  error?: Maybe<Error>;
  /** User-editable current pivot config (same shape as suggestedPivotConfig). Seeded from suggestedPivotConfig and mutated by refine hints + UI edits. */
  pivotConfig?: Maybe<Scalars['JSON']>;
  queryId?: Maybe<Scalars['String']>;
  /** 1-2 sentence AI rationale shown above the table. */
  reasoning?: Maybe<Scalars['String']>;
  /** Total row count fetched for the drill (capped at MAX_FULL_REPORT_ROWS like Full Report). */
  rowCount?: Maybe<Scalars['Int']>;
  status: DrillDownStatus;
  /** Immutable AI first suggestion: { rows, cols, values: [{field, aggregation}], totals, reasoning, description }. */
  suggestedPivotConfig?: Maybe<Scalars['JSON']>;
  /** True when the underlying SQL produced more rows than the row cap. */
  truncated?: Maybe<Scalars['Boolean']>;
};

export type ThreadResponseForecastDetail = {
  __typename?: 'ThreadResponseForecastDetail';
  error?: Maybe<Error>;
  executionTimeMs?: Maybe<Scalars['Float']>;
  input?: Maybe<Scalars['JSON']>;
  plotlyHtml?: Maybe<Scalars['String']>;
  queryId?: Maybe<Scalars['String']>;
  results?: Maybe<Scalars['JSON']>;
  status: ChartTaskStatus;
};

/** Structured answer + suggested grouping config produced by /v1/full-reports against the complete result set. */
export type ThreadResponseFullReportDetail = {
  __typename?: 'ThreadResponseFullReportDetail';
  /** Compact aggregate summary the LLM was given (per-column stats, top-K, etc.). */
  aggregatesSummary?: Maybe<Scalars['JSON']>;
  error?: Maybe<Error>;
  queryId?: Maybe<Scalars['String']>;
  /** Total row count seen by the aggregator (pre-LLM). */
  rowCount?: Maybe<Scalars['Int']>;
  status: FullReportStatus;
  /** { executive_summary, kpis[], key_findings[], narrative, recommendations[] } from the LLM. */
  structuredAnswer?: Maybe<Scalars['JSON']>;
  /** { primary, secondary, subtotal_columns[] } — pre-fills the GroupByPicker, user can override. */
  suggestedGroupings?: Maybe<Scalars['JSON']>;
  /** True when the underlying SQL produced more rows than the MAX_FULL_REPORT_ROWS cap; rowCount reflects the capped (visible) row count. */
  truncated?: Maybe<Scalars['Boolean']>;
};

export type ThreadResponseUniqueWhereInput = {
  id: Scalars['Int'];
};

export type ThreadScheduleInput = {
  cron?: InputMaybe<Scalars['String']>;
  day?: InputMaybe<CacheScheduleDayEnum>;
  frequency: ScheduleFrequencyEnum;
  hour?: InputMaybe<Scalars['Int']>;
  minute?: InputMaybe<Scalars['Int']>;
  timezone?: InputMaybe<Scalars['String']>;
};

export type ThreadSettings = {
  __typename?: 'ThreadSettings';
  archived: Scalars['Boolean'];
  cacheEnabled: Scalars['Boolean'];
  id: Scalars['Int'];
  nextScheduledAt?: Maybe<Scalars['String']>;
  pinned: Scalars['Boolean'];
  scheduleCron?: Maybe<Scalars['String']>;
  scheduleFrequency?: Maybe<ScheduleFrequencyEnum>;
  scheduleTimezone?: Maybe<Scalars['String']>;
  tags?: Maybe<Scalars['JSON']>;
  threadId: Scalars['Int'];
  type: Scalars['String'];
};

export type ThreadUniqueWhereInput = {
  id: Scalars['Int'];
};

export type TimeGrainInput = {
  dateParts: Array<Scalars['String']>;
  name: Scalars['String'];
  refColumn: Scalars['String'];
};

export type UpdateCalculatedFieldInput = {
  customExpression?: InputMaybe<Scalars['String']>;
  expression?: InputMaybe<ExpressionName>;
  lineage?: InputMaybe<Array<Scalars['Int']>>;
  name: Scalars['String'];
};

export type UpdateCalculatedFieldMetadataInput = {
  description?: InputMaybe<Scalars['String']>;
  id: Scalars['Int'];
};

export type UpdateCalculatedFieldWhere = {
  id: Scalars['Int'];
};

export type UpdateColumnMetadataInput = {
  description?: InputMaybe<Scalars['String']>;
  displayName?: InputMaybe<Scalars['String']>;
  id: Scalars['Int'];
};

export type UpdateCurrentProjectInput = {
  language: ProjectLanguage;
};

export type UpdateDashboardItemInput = {
  displayName: Scalars['String'];
};

export type UpdateDashboardItemLayoutsInput = {
  layouts: Array<ItemLayoutInput>;
};

export type UpdateDataSourceInput = {
  connectionInfo?: InputMaybe<Scalars['JSON']>;
  displayName?: InputMaybe<Scalars['String']>;
  properties: Scalars['JSON'];
  version?: InputMaybe<Scalars['String']>;
};

export type UpdateInstructionInput = {
  instruction?: InputMaybe<Scalars['String']>;
  isDefault?: InputMaybe<Scalars['Boolean']>;
  questions?: InputMaybe<Array<Scalars['String']>>;
};

export type UpdateModelInput = {
  fields: Array<Scalars['String']>;
  primaryKey?: InputMaybe<Scalars['String']>;
};

export type UpdateModelMetadataInput = {
  calculatedFields?: InputMaybe<Array<UpdateCalculatedFieldMetadataInput>>;
  columns?: InputMaybe<Array<UpdateColumnMetadataInput>>;
  description?: InputMaybe<Scalars['String']>;
  displayName?: InputMaybe<Scalars['String']>;
  nestedColumns?: InputMaybe<Array<UpdateNestedColumnMetadataInput>>;
  relationships?: InputMaybe<Array<UpdateRelationshipMetadataInput>>;
};

export type UpdateNestedColumnMetadataInput = {
  description?: InputMaybe<Scalars['String']>;
  displayName?: InputMaybe<Scalars['String']>;
  id: Scalars['Int'];
};

export type UpdateRelationInput = {
  type: RelationType;
};

export type UpdateRelationshipMetadataInput = {
  description?: InputMaybe<Scalars['String']>;
  id: Scalars['Int'];
};

export type UpdateReportTemplateInput = {
  config?: InputMaybe<Scalars['JSON']>;
  name?: InputMaybe<Scalars['String']>;
};

export type UpdateSavedDrillDownInput = {
  description?: InputMaybe<Scalars['String']>;
  drillStack?: InputMaybe<Scalars['JSON']>;
  name?: InputMaybe<Scalars['String']>;
  pivotConfig?: InputMaybe<Scalars['JSON']>;
  rowsPerPage?: InputMaybe<Scalars['Int']>;
};

export type UpdateSavedFullReportInput = {
  description?: InputMaybe<Scalars['String']>;
  groupByConfig?: InputMaybe<Scalars['JSON']>;
  name?: InputMaybe<Scalars['String']>;
  rowsPerPage?: InputMaybe<Scalars['Int']>;
};

export type UpdateSavedReportInput = {
  description?: InputMaybe<Scalars['String']>;
  name?: InputMaybe<Scalars['String']>;
  templateId?: InputMaybe<Scalars['Int']>;
};

export type UpdateSqlPairInput = {
  question?: InputMaybe<Scalars['String']>;
  sql?: InputMaybe<Scalars['String']>;
};

export type UpdateThreadInput = {
  summary?: InputMaybe<Scalars['String']>;
};

export type UpdateThreadResponseInput = {
  sql?: InputMaybe<Scalars['String']>;
};

export type UpdateThreadSettingsInput = {
  archived?: InputMaybe<Scalars['Boolean']>;
  cacheEnabled?: InputMaybe<Scalars['Boolean']>;
  pinned?: InputMaybe<Scalars['Boolean']>;
  schedule?: InputMaybe<ThreadScheduleInput>;
  tags?: InputMaybe<Scalars['JSON']>;
  type?: InputMaybe<Scalars['String']>;
};

export type UpdateViewColumnMetadataInput = {
  description?: InputMaybe<Scalars['String']>;
  referenceName: Scalars['String'];
};

export type UpdateViewMetadataInput = {
  columns?: InputMaybe<Array<UpdateViewColumnMetadataInput>>;
  description?: InputMaybe<Scalars['String']>;
  displayName?: InputMaybe<Scalars['String']>;
};

export type UploadModelSetSnapshotInput = {
  /** Raw JSON contents of the snapshot. */
  contents: Scalars['String'];
  /** Suggested filename. Will be slugged and may be suffixed to avoid collisions. */
  filename: Scalars['String'];
};

export type UserRoleAssignment = {
  __typename?: 'UserRoleAssignment';
  projectId: Scalars['Int'];
  roleName: Scalars['String'];
};

export type UserWhereInput = {
  id: Scalars['Int'];
};

export type UserWithRoles = {
  __typename?: 'UserWithRoles';
  email: Scalars['String'];
  externalId: Scalars['String'];
  fullName?: Maybe<Scalars['String']>;
  id: Scalars['Int'];
  isAdmin: Scalars['Boolean'];
  roles: Array<UserRoleAssignment>;
  status: Scalars['String'];
};

export type ValidateCalculatedFieldInput = {
  columnId?: InputMaybe<Scalars['Int']>;
  modelId: Scalars['Int'];
  name: Scalars['String'];
};

export type ValidateViewInput = {
  name: Scalars['String'];
};

export type ViewInfo = {
  __typename?: 'ViewInfo';
  displayName: Scalars['String'];
  id: Scalars['Int'];
  name: Scalars['String'];
  statement: Scalars['String'];
};

export type ViewValidationResponse = {
  __typename?: 'ViewValidationResponse';
  message?: Maybe<Scalars['String']>;
  valid: Scalars['Boolean'];
};

export type ViewWhereUniqueInput = {
  id: Scalars['Int'];
};

export type WhereIdInput = {
  id: Scalars['Int'];
};
