import { gql } from 'apollo-server-micro';

export const typeDefs = gql`
  scalar JSON
  scalar DialectSQL

  enum ApiType {
    GENERATE_SQL
    RUN_SQL
    GENERATE_VEGA_CHART
    GENERATE_SUMMARY
    ASK
    GET_INSTRUCTIONS
    CREATE_INSTRUCTION
    UPDATE_INSTRUCTION
    DELETE_INSTRUCTION
    CREATE_SQL_PAIR
    UPDATE_SQL_PAIR
    DELETE_SQL_PAIR
    GET_SQL_PAIRS
    GET_MODELS
    STREAM_ASK
    STREAM_GENERATE_SQL
  }

  input ApiHistoryFilterInput {
    apiType: ApiType
    statusCode: Int
    threadId: String
    projectId: Int
    startDate: String
    endDate: String
  }

  input ApiHistoryPaginationInput {
    offset: Int!
    limit: Int!
  }

  type ApiHistoryResponse {
    id: String!
    projectId: Int!
    apiType: ApiType!
    threadId: String
    headers: JSON
    requestPayload: JSON
    responsePayload: JSON
    statusCode: Int
    durationMs: Int
    createdAt: String!
    updatedAt: String!
  }

  type ApiHistoryPaginatedResponse {
    items: [ApiHistoryResponse!]!
    total: Int!
    hasMore: Boolean!
  }

  enum DataSourceName {
    ATHENA
    BIG_QUERY
    DUCKDB
    POSTGRES
    MYSQL
    ORACLE
    MSSQL
    CLICK_HOUSE
    TRINO
    SNOWFLAKE
    REDSHIFT
  }

  enum RedshiftConnectionType {
    redshift
    redshift_iam
  }

  enum ExpressionName {
    # Aggregations
    AVG
    COUNT
    COUNT_DISTINCT
    COUNT_IF
    MAX
    MIN
    SUM
    STDDEV
    VARIANCE
    STRING_AGG

    # Math
    ABS
    CBRT
    CEIL
    CEILING
    EXP
    FLOOR
    LN
    LOG10
    ROUND
    SIGN
    SQRT

    # String
    LENGTH
    LOWER
    UPPER
    TRIM
    LTRIM
    RTRIM
    INITCAP
    REVERSE
    MD5

    # Date / Time (single-column)
    EXTRACT_YEAR
    EXTRACT_MONTH
    EXTRACT_DAY
    EXTRACT_QUARTER
    EXTRACT_WEEK
    EXTRACT_DOW
    EXTRACT_HOUR
    DATE_TRUNC_DAY
    DATE_TRUNC_MONTH
    DATE_TRUNC_QUARTER
    DATE_TRUNC_YEAR

    # Boolean / null
    IS_NULL
    IS_NOT_NULL

    # Cast
    CAST_TEXT
    CAST_INT
    CAST_NUMERIC
    CAST_DATE
    CAST_TIMESTAMP
  }

  enum SampleDatasetName {
    HR
    ECOMMERCE
    NBA
    MUSIC
  }

  enum SyncStatus {
    IN_PROGRESS
    SYNCRONIZED
    UNSYNCRONIZED
  }

  enum SchemaChangeType {
    DELETED_TABLES
    DELETED_COLUMNS
    MODIFIED_COLUMNS
  }

  enum ProjectLanguage {
    EN
    ES
    FR
    ZH_TW
    ZH_CN
    DE
    PT
    RU
    JA
    KO
    IT
    FA_IR
    AR
    NL
  }

  type DataSource {
    type: DataSourceName!
    properties: JSON!
    # Show the name if the data source setup comes from a sample
    sampleDataset: SampleDatasetName
  }

  input WhereIdInput {
    id: Int!
  }

  input DataSourceInput {
    type: DataSourceName!
    properties: JSON!
  }

  input SampleDatasetInput {
    name: SampleDatasetName!
  }

  type CompactTable {
    name: String!
    columns: [CompactColumn!]!
    properties: JSON
  }

  input MDLModelSubmitInput {
    name: String!
    columns: [String!]!
  }

  enum RelationType {
    ONE_TO_ONE
    ONE_TO_MANY
    MANY_TO_ONE
  }

  enum OnboardingStatus {
    NOT_STARTED
    DATASOURCE_SAVED
    ONBOARDING_FINISHED
    WITH_SAMPLE_DATASET
  }

  enum NodeType {
    MODEL
    METRIC
    VIEW
    RELATION
    FIELD
    CALCULATED_FIELD
  }

  type Relation {
    fromModelId: Int!
    fromModelReferenceName: String!
    fromColumnId: Int!
    fromColumnReferenceName: String!
    toModelId: Int!
    toModelReferenceName: String!
    toColumnId: Int!
    toColumnReferenceName: String!
    type: RelationType!
    name: String!
  }

  type RecommendRelations {
    id: Int!
    displayName: String!
    referenceName: String!
    relations: [Relation]!
  }

  input RelationInput {
    fromModelId: Int!
    fromColumnId: Int!
    toModelId: Int!
    toColumnId: Int!
    type: RelationType!
  }

  input UpdateRelationInput {
    type: RelationType!
  }

  input SaveRelationInput {
    relations: [RelationInput]!
  }

  input SaveTablesInput {
    tables: [String!]!
  }

  type CompactColumn {
    name: String!
    type: String!
    properties: JSON
  }

  input CustomFieldInput {
    name: String!
    expression: String!
  }

  input CalculatedFieldInput {
    name: String!
    expression: String!
    lineage: [Int!]!
    diagram: JSON
  }

  input CreateModelInput {
    sourceTableName: String!
    fields: [String!]!
    primaryKey: String
  }

  input CreateCalculatedFieldInput {
    modelId: Int!
    name: String!
    # Function-mode fields. Required unless customExpression is provided.
    expression: ExpressionName
    lineage: [Int!]
    # Custom-mode field. Raw SQL expression. When set, expression/lineage are ignored.
    customExpression: String
  }

  input UpdateCalculatedFieldInput {
    name: String!
    expression: ExpressionName
    lineage: [Int!]
    customExpression: String
  }

  input UpdateCalculatedFieldWhere {
    id: Int!
  }

  input ValidateCalculatedFieldInput {
    name: String!
    modelId: Int!
    columnId: Int
  }

  type CalculatedFieldValidationResponse {
    valid: Boolean!
    message: String
  }

  input GenerateCalculatedFieldExpressionInput {
    modelId: Int!
    description: String!
  }

  type GenerateCalculatedFieldExpressionResponse {
    expression: String!
    reason: String
  }

  input ModelWhereInput {
    id: Int!
  }

  input UpdateModelInput {
    fields: [String!]!
    primaryKey: String
  }

  # Metadata related
  input UpdateNestedColumnMetadataInput {
    id: Int!
    displayName: String
    description: String
  }

  input UpdateColumnMetadataInput {
    id: Int!
    displayName: String
    description: String
  }

  input UpdateCalculatedFieldMetadataInput {
    id: Int!
    description: String
  }

  input UpdateRelationshipMetadataInput {
    id: Int!
    description: String
  }

  input UpdateViewColumnMetadataInput {
    referenceName: String!
    description: String
  }

  input UpdateModelMetadataInput {
    displayName: String # Model display name, i,e, the alias of the model
    description: String # Model description
    columns: [UpdateColumnMetadataInput!] # Update column metadata
    nestedColumns: [UpdateNestedColumnMetadataInput!] # Update nested column metadata
    calculatedFields: [UpdateCalculatedFieldMetadataInput!] # Update calculated field metadata
    relationships: [UpdateRelationshipMetadataInput!] # Update relationship metadata
  }

  input UpdateViewMetadataInput {
    displayName: String # View display name, i,e, the alias of the view
    description: String # View description
    columns: [UpdateViewColumnMetadataInput!]
  }

  type NestedFieldInfo {
    id: Int!
    displayName: String!
    referenceName: String!
    sourceColumnName: String!
    columnPath: [String!]!
    type: String!
    properties: JSON!
  }

  type FieldInfo {
    id: Int!
    displayName: String!
    referenceName: String!
    sourceColumnName: String!
    type: String
    isCalculated: Boolean!
    notNull: Boolean!
    expression: String
    properties: JSON
    nestedColumns: [NestedFieldInfo!]
  }

  type ModelInfo {
    id: Int!
    displayName: String!
    referenceName: String!
    sourceTableName: String!
    refSql: String
    primaryKey: String
    cached: Boolean!
    refreshTime: String
    description: String
    fields: [FieldInfo]!
    calculatedFields: [FieldInfo]!
    properties: JSON
  }

  type DetailedNestedColumn {
    id: Int!
    displayName: String!
    referenceName: String!
    sourceColumnName: String!
    columnPath: [String!]!
    type: String
    properties: JSON
  }

  type DetailedColumn {
    displayName: String!
    referenceName: String!
    sourceColumnName: String!
    type: String
    isCalculated: Boolean!
    notNull: Boolean!
    properties: JSON!
    nestedColumns: [DetailedNestedColumn!]
  }

  type DetailedRelation {
    fromModelId: Int!
    fromColumnId: Int!
    toModelId: Int!
    toColumnId: Int!
    type: RelationType!
    name: String!
    properties: JSON!
  }

  type DetailedModel {
    displayName: String!
    referenceName: String!
    sourceTableName: String!
    refSql: String!
    primaryKey: String
    cached: Boolean!
    refreshTime: String
    description: String
    fields: [DetailedColumn]
    calculatedFields: [DetailedColumn]
    relations: [DetailedRelation]
    properties: JSON!
  }

  # View
  type ViewInfo {
    id: Int!
    name: String!
    statement: String!
    displayName: String!
  }

  input ViewWhereUniqueInput {
    id: Int!
  }

  input PreviewViewDataInput {
    id: Int!
    # It will return default 500 rows if not specified limit
    # refer: DEFAULT_PREVIEW_LIMIT
    limit: Int
  }

  input CreateViewInput {
    name: String!
    responseId: Int!
  }

  input ValidateViewInput {
    name: String!
  }

  type ViewValidationResponse {
    valid: Boolean!
    message: String
  }

  # onboarding
  type OnboardingStatusResponse {
    status: OnboardingStatus
  }

  type ModelSyncResponse {
    status: SyncStatus!
  }

  type Diagram {
    models: [DiagramModel]!
    views: [DiagramView]!
  }

  type DiagramView {
    id: String!
    viewId: Int!
    nodeType: NodeType!
    statement: String!
    displayName: String!
    referenceName: String!
    fields: [DiagramViewField]!
    description: String
  }

  type DiagramViewField {
    id: String!
    displayName: String!
    referenceName: String!
    type: String!
    nodeType: NodeType!
    description: String
  }

  type DiagramModel {
    id: String!
    modelId: Int!
    nodeType: NodeType!
    displayName: String!
    referenceName: String!
    sourceTableName: String!
    refSql: String
    cached: Boolean!
    refreshTime: String
    description: String
    fields: [DiagramModelField]!
    calculatedFields: [DiagramModelField]!
    relationFields: [DiagramModelRelationField]!
  }

  type DiagramModelNestedField {
    id: String!
    nestedColumnId: Int!
    displayName: String!
    referenceName: String!
    columnPath: [String!]!
    type: String!
    description: String
  }

  type DiagramModelField {
    id: String!
    columnId: Int!
    nodeType: NodeType!
    type: String!
    displayName: String!
    referenceName: String!
    description: String
    isPrimaryKey: Boolean!
    expression: String
    aggregation: String
    lineage: [Int!]
    customExpression: String
    nestedFields: [DiagramModelNestedField!]
  }

  type DiagramModelRelationField {
    id: String!
    relationId: Int!
    nodeType: NodeType!
    type: RelationType!
    displayName: String!
    referenceName: String!
    description: String
    fromModelId: Int!
    fromModelName: String!
    fromModelDisplayName: String!
    fromColumnId: Int!
    fromColumnName: String!
    fromColumnDisplayName: String!
    toModelId: Int!
    toModelName: String!
    toModelDisplayName: String!
    toColumnId: Int!
    toColumnName: String!
    toColumnDisplayName: String!
  }

  input SimpleMeasureInput {
    name: String!
    type: String!
    isCalculated: Boolean!
    notNull: Boolean!
    properties: JSON!
  }

  input DimensionInput {
    name: String!
    type: String!
    isCalculated: Boolean!
    notNull: Boolean!
    properties: JSON!
  }

  input TimeGrainInput {
    name: String!
    refColumn: String!
    dateParts: [String!]!
  }

  input CreateSimpleMetricInput {
    name: String!
    displayName: String!
    description: String
    cached: Boolean!
    refreshTime: String
    model: String!
    properties: JSON!
    measure: [SimpleMeasureInput!]!
    dimension: [DimensionInput!]!
    timeGrain: [TimeGrainInput!]!
  }

  # Task
  type Task {
    id: String!
  }

  # Error
  type Error {
    code: String
    shortMessage: String
    message: String
    stacktrace: [String]
  }

  # Asking Task
  input AskingTaskInput {
    question: String!
    # Used for follow-up questions
    threadId: Int
  }

  enum AskingTaskStatus {
    UNDERSTANDING
    SEARCHING
    PLANNING
    GENERATING
    CORRECTING
    FINISHED
    FAILED
    STOPPED
  }

  enum AskingTaskType {
    GENERAL
    TEXT_TO_SQL
    MISLEADING_QUERY
  }

  enum ChartTaskStatus {
    FETCHING
    GENERATING
    FINISHED
    FAILED
    STOPPED
  }

  enum ChartType {
    BAR
    PIE
    LINE
    MULTI_LINE
    AREA
    GROUPED_BAR
    STACKED_BAR
  }

  enum ResultCandidateType {
    VIEW # View type candidate is provided basd on a saved view
    LLM # LLM type candidate is created by LLM
    SQL_PAIR # SQL pair type candidate is created by SQL pair
  }

  type ResultCandidate {
    type: ResultCandidateType!
    sql: String!
    view: ViewInfo
    sqlPair: SqlPair
  }

  type AskingTask {
    status: AskingTaskStatus!
    type: AskingTaskType
    error: Error
    candidates: [ResultCandidate!]!
    rephrasedQuestion: String
    intentReasoning: String
    sqlGenerationReasoning: String
    retrievedTables: [String!]
    invalidSql: String
    traceId: String
    queryId: String
  }

  input InstantRecommendedQuestionsInput {
    previousQuestions: [String!]
  }

  enum RecommendedQuestionsTaskStatus {
    NOT_STARTED
    GENERATING
    FINISHED
    FAILED
  }

  type ResultQuestion {
    question: String!
    category: String!
    sql: String!
  }

  type RecommendedQuestionsTask {
    status: RecommendedQuestionsTaskStatus!
    questions: [ResultQuestion!]!
    error: Error
  }

  # Thread
  input CreateThreadInput {
    question: String
    sql: String
    taskId: String
  }

  input CreateThreadResponseInput {
    question: String
    sql: String
    taskId: String
  }

  input ThreadUniqueWhereInput {
    id: Int!
  }

  input UpdateThreadInput {
    summary: String
  }

  input ThreadResponseUniqueWhereInput {
    id: Int!
  }

  input UpdateThreadResponseInput {
    sql: String
  }

  input AdjustThreadResponseChartInput {
    "Chart type. Required for the legacy Vega-Lite tab; the new AntD-Plots Charts tab leaves this null and uses the hint field instead."
    chartType: ChartType
    xAxis: String
    yAxis: String
    xOffset: String
    color: String
    theta: String
    "Free-form natural-language refinement for the AntD-Plots adjustment pipeline."
    hint: String
  }

  input GenerateForecastInput {
    dateColumn: String!
    targetColumn: String!
    periods: Int
    frequency: String
    models: [String!]
    trainSplit: Float
    numSamples: Int
    title: String
  }

  input AdjustThreadResponseInput {
    tables: [String!]
    sqlGenerationReasoning: String
    sql: String
  }

  input PreviewDataInput {
    responseId: Int!
    # Optional, only used for preview data of a single step
    stepIndex: Int
    # It will return default 500 rows if not specified limit
    # refer: DEFAULT_PREVIEW_LIMIT
    limit: Int
  }

  type DetailStep {
    summary: String!
    sql: String!
    cteName: String
  }

  enum ThreadResponseAnswerStatus {
    NOT_STARTED
    FETCHING_DATA
    PREPROCESSING
    STREAMING
    FINISHED
    FAILED
    INTERRUPTED
  }

  type ThreadResponseAnswerDetail {
    queryId: String
    status: ThreadResponseAnswerStatus
    error: Error
    numRowsUsedInLLM: Int
    content: String
  }

  type ThreadResponseBreakdownDetail {
    queryId: String
    status: AskingTaskStatus!
    error: Error
    description: String
    steps: [DetailStep!]
  }

  type ThreadResponseChartDetail {
    queryId: String
    status: ChartTaskStatus!
    error: Error
    description: String
    chartType: ChartType
    chartSchema: JSON
    adjustment: Boolean
  }

  "AI-suggested pivot layout returned by generatePivotSuggestion / pivotSuggestionResult."
  type PivotSuggestionValue {
    field: String!
    aggregation: String!
  }

  type PivotSuggestionTotals {
    rowGrandTotals: Boolean!
    rowSubTotals: Boolean!
    colGrandTotals: Boolean!
    colSubTotals: Boolean!
  }

  type PivotSuggestionPayload {
    reasoning: String!
    description: String!
    rows: [String!]!
    cols: [String!]!
    values: [PivotSuggestionValue!]!
    totals: PivotSuggestionTotals!
  }

  type GeneratePivotSuggestionResponse {
    queryId: String!
  }

  enum PivotSuggestionStatus {
    FETCHING
    GENERATING
    FINISHED
    FAILED
    STOPPED
  }

  type PivotSuggestionResult {
    status: PivotSuggestionStatus!
    error: Error
    response: PivotSuggestionPayload
  }

  enum ThreadResponseAdjustmentType {
    REASONING
    APPLY_SQL
  }

  type ThreadResponseAdjustment {
    type: ThreadResponseAdjustmentType!
    payload: JSON
  }

  type AdjustmentTask {
    queryId: String
    status: AskingTaskStatus
    error: Error
    sql: String
    traceId: String
    invalidSql: String
  }

  type ThreadResponseForecastDetail {
    queryId: String
    status: ChartTaskStatus!
    error: Error
    plotlyHtml: String
    results: JSON
    executionTimeMs: Float
    input: JSON
  }

  enum FullReportStatus {
    FETCHING
    GENERATING
    FINISHED
    FAILED
    STOPPED
  }

  "Structured answer + suggested grouping config produced by /v1/full-reports against the complete result set."
  type ThreadResponseFullReportDetail {
    queryId: String
    status: FullReportStatus!
    error: Error
    "Total row count seen by the aggregator (pre-LLM)."
    rowCount: Int
    "True when the underlying SQL produced more rows than the MAX_FULL_REPORT_ROWS cap; rowCount reflects the capped (visible) row count."
    truncated: Boolean
    "Compact aggregate summary the LLM was given (per-column stats, top-K, etc.)."
    aggregatesSummary: JSON
    "{ executive_summary, kpis[], key_findings[], narrative, recommendations[] } from the LLM."
    structuredAnswer: JSON
    "{ primary, secondary, subtotal_columns[] } — pre-fills the GroupByPicker, user can override."
    suggestedGroupings: JSON
  }

  enum DrillDownStatus {
    FETCHING
    GENERATING
    FINISHED
    FAILED
    STOPPED
  }

  "AI-suggested pivot layout + user-edited pivot state + drill stack for the Drill Down tab. Initial AI suggestion is produced by /v1/pivot-suggestions; refinements use /v1/drill-down-adjustments."
  type ThreadResponseDrillDownDetail {
    queryId: String
    status: DrillDownStatus!
    error: Error
    "Total row count fetched for the drill (capped at MAX_FULL_REPORT_ROWS like Full Report)."
    rowCount: Int
    "True when the underlying SQL produced more rows than the row cap."
    truncated: Boolean
    "Compact aggregate summary the AI was given (per-column stats, etc.)."
    aggregatesSummary: JSON
    "Immutable AI first suggestion: { rows, cols, values: [{field, aggregation}], totals, reasoning, description }."
    suggestedPivotConfig: JSON
    "1-2 sentence AI rationale shown above the table."
    reasoning: String
    "1-2 sentence AI summary of what the pivot displays."
    description: String
    "User-editable current pivot config (same shape as suggestedPivotConfig). Seeded from suggestedPivotConfig and mutated by refine hints + UI edits."
    pivotConfig: JSON
    "Drill stack: [{ dimensionKey, filterValue, label }] applied as predicates before pivoting."
    drillStack: JSON
  }

  type ThreadResponse {
    id: Int!
    threadId: Int!
    question: String!
    sql: String
    view: ViewInfo
    breakdownDetail: ThreadResponseBreakdownDetail
    answerDetail: ThreadResponseAnswerDetail
    chartDetail: ThreadResponseChartDetail
    newChartDetail: ThreadResponseChartDetail
    forecastDetail: ThreadResponseForecastDetail
    fullReportDetail: ThreadResponseFullReportDetail
    drillDownDetail: ThreadResponseDrillDownDetail
    askingTask: AskingTask
    adjustment: ThreadResponseAdjustment
    adjustmentTask: AdjustmentTask
  }

  # Thread only consists of basic information of a thread
  type Thread {
    id: Int!
    summary: String!
    settings: ThreadSettings
    createdByUserId: Int
    # Current user may rename/delete (owner or admin)
    canManage: Boolean!
    # Current user may add follow-ups or change answers (owner, analyst+)
    canEdit: Boolean!
  }

  # Detailed thread consists of thread and thread responses
  type DetailedThread {
    id: Int!
    responses: [ThreadResponse!]!
    canManage: Boolean!
    canEdit: Boolean!
  }

  # Thread settings for classification, flags, caching and scheduling
  type ThreadSettings {
    id: Int!
    threadId: Int!
    type: String!
    pinned: Boolean!
    archived: Boolean!
    tags: JSON
    cacheEnabled: Boolean!
    scheduleFrequency: ScheduleFrequencyEnum
    scheduleTimezone: String
    scheduleCron: String
    nextScheduledAt: String
  }

  input ThreadScheduleInput {
    frequency: ScheduleFrequencyEnum!
    hour: Int
    minute: Int
    day: CacheScheduleDayEnum
    timezone: String
    cron: String
  }

  input UpdateThreadSettingsInput {
    type: String
    pinned: Boolean
    archived: Boolean
    tags: JSON
    cacheEnabled: Boolean
    schedule: ThreadScheduleInput
  }

  type SuggestedQuestion {
    question: String!
    label: String!
  }
  # Ask Questions Responses
  type SuggestedQuestionResponse {
    questions: [SuggestedQuestion]!
  }

  # Settings
  input UpdateDataSourceInput {
    properties: JSON!
  }

  input UpdateCurrentProjectInput {
    language: ProjectLanguage!
  }

  type Settings {
    productVersion: String!
    dataSource: DataSource!
    language: ProjectLanguage!
  }

  type GetMDLResult {
    hash: String!
    mdl: String
  }

  input PreviewSQLDataInput {
    sql: String!
    projectId: String
    limit: Int
    dryRun: Boolean
  }

  # Schema Change
  type SchemaChange {
    deletedTables: [DetailedChangeTable!]
    deletedColumns: [DetailedChangeTable!]
    modifiedColumns: [DetailedChangeTable!]
    lastSchemaChangeTime: String
  }

  type DetailedChangeTable {
    sourceTableName: String!
    displayName: String!
    columns: [DetailedChangeColumn!]!
    calculatedFields: [DetailedAffectedCalculatedFields!]!
    relationships: [DetailedAffectedRelationships!]!
  }

  type DetailedChangeColumn {
    sourceColumnName: String!
    displayName: String!
    type: String!
  }

  type DetailedAffectedCalculatedFields {
    displayName: String!
    referenceName: String!
    type: String!
  }

  type DetailedAffectedRelationships {
    displayName: String!
    referenceName: String!
  }

  input ResolveSchemaChangeWhereInput {
    type: SchemaChangeType!
  }

  # Learning
  type LearningRecord {
    paths: [String!]!
  }

  input SaveLearningRecordInput {
    path: String!
  }

  # Dashboard
  enum DashboardItemType {
    BAR
    PIE
    LINE
    MULTI_LINE
    AREA
    GROUPED_BAR
    STACKED_BAR
    NEW_CHART
    TABLE
    NUMBER
  }

  input DashboardItemWhereInput {
    id: Int!
  }

  input CreateDashboardItemInput {
    itemType: DashboardItemType!
    responseId: Int!
  }

  input UpdateDashboardItemInput {
    displayName: String!
  }

  input ItemLayoutInput {
    itemId: Int!
    x: Int!
    y: Int!
    w: Int!
    h: Int!
  }

  input UpdateDashboardItemLayoutsInput {
    layouts: [ItemLayoutInput!]!
  }

  input DeleteDashboardItemInput {
    itemId: Int!
  }

  input PreviewItemSQLInput {
    itemId: Int!
    limit: Int
    refresh: Boolean = false
  }

  type PreviewItemResponse {
    data: JSON!
    cacheHit: Boolean!
    cacheCreatedAt: String
    cacheOverrodeAt: String
    override: Boolean!
  }

  input SetDashboardScheduleInput {
    cacheEnabled: Boolean!
    schedule: SetDashboardScheduleData
  }

  type DashboardSchedule {
    frequency: ScheduleFrequencyEnum
    hour: Int
    minute: Int
    day: CacheScheduleDayEnum
    timezone: String
    cron: String
  }

  input SetDashboardScheduleData {
    frequency: ScheduleFrequencyEnum!
    hour: Int
    minute: Int
    day: CacheScheduleDayEnum
    timezone: String
    cron: String
  }

  enum ScheduleFrequencyEnum {
    DAILY
    WEEKLY
    CUSTOM
    NEVER
  }

  enum CacheScheduleDayEnum {
    SUN
    MON
    TUE
    WED
    THU
    FRI
    SAT
  }

  type DashboardItemLayout {
    x: Int!
    y: Int!
    w: Int!
    h: Int!
  }

  type DashboardItemDetail {
    sql: String!
    chartSchema: JSON
  }

  type DashboardItem {
    id: Int!
    dashboardId: Int!
    type: DashboardItemType!
    layout: DashboardItemLayout!
    detail: DashboardItemDetail!
    displayName: String
  }

  type Dashboard {
    id: Int!
    projectId: Int!
    name: String!
    cacheEnabled: Boolean!
    scheduleFrequency: ScheduleFrequencyEnum
    scheduleTimezone: String
    scheduleCron: String
    nextScheduledAt: String
  }

  type DetailedDashboard {
    id: Int!
    name: String!
    description: String
    cacheEnabled: Boolean!
    nextScheduledAt: String
    schedule: DashboardSchedule
    items: [DashboardItem!]!
  }

  type SqlPair {
    id: Int!
    projectId: Int!
    sql: String!
    question: String!
    createdAt: String
    updatedAt: String
  }

  input CreateSqlPairInput {
    sql: String!
    question: String!
  }

  input UpdateSqlPairInput {
    sql: String
    question: String
  }

  input SqlPairWhereUniqueInput {
    id: Int!
  }

  input GenerateQuestionInput {
    sql: String!
  }

  input ModelSubstituteInput {
    sql: DialectSQL!
  }

  type Instruction {
    id: Int!
    projectId: Int!
    instruction: String!
    questions: [String!]!
    isDefault: Boolean!
    createdAt: String!
    updatedAt: String!
  }

  input CreateInstructionInput {
    instruction: String!
    questions: [String!]!
    isDefault: Boolean!
  }

  input UpdateInstructionInput {
    instruction: String
    questions: [String!]
    isDefault: Boolean
  }

  input InstructionWhereInput {
    id: Int!
  }

  # KDAPT multi-model: Model Set Snapshot (per-project JSON export)
  type ModelSetSnapshot {
    filename: String!
    projectId: Int!
    projectDisplayName: String!
    exportedAt: String!
    deployHash: String!
    modelCount: Int!
    relationCount: Int!
    viewCount: Int!
    sizeBytes: Int!
  }

  type ModelSetRestoreResult {
    modelsUpdated: Int!
    columnsUpdated: Int!
    relationsCreated: Int!
    relationsSkipped: Int!
    viewsCreated: Int!
    warnings: [String!]!
  }

  input RestoreModelSetSnapshotInput {
    filename: String!
    targetProjectId: Int!
  }

  input UploadModelSetSnapshotInput {
    "Suggested filename. Will be slugged and may be suffixed to avoid collisions."
    filename: String!
    "Raw JSON contents of the snapshot."
    contents: String!
  }

  # Query and Mutation
  type Query {
    # On Boarding Steps
    listDataSourceTables: [CompactTable!]!
    autoGenerateRelation: [RecommendRelations!]!
    onboardingStatus: OnboardingStatusResponse!

    # Modeling Page
    listModels: [ModelInfo!]!
    model(where: ModelWhereInput!): DetailedModel!
    modelSync: ModelSyncResponse!
    diagram: Diagram!
    schemaChange: SchemaChange!

    # View
    listViews: [ViewInfo!]!
    view(where: ViewWhereUniqueInput!): ViewInfo!

    # Ask
    askingTask(taskId: String!): AskingTask
    suggestedQuestions: SuggestedQuestionResponse!
    threads: [Thread!]!
    thread(threadId: Int!): DetailedThread!
    threadResponse(responseId: Int!): ThreadResponse!
    nativeSql(responseId: Int!): String!
    threadSettings(threadId: Int!): ThreadSettings

    "Poll for the AI pivot-layout suggestion result. status FINISHED → response is populated; FAILED → error is populated."
    pivotSuggestionResult(queryId: String!): PivotSuggestionResult!

    # Adjustment
    adjustmentTask(taskId: String!): AdjustmentTask

    # Settings
    settings: Settings!

    # System
    getMDL(hash: String!): GetMDLResult!

    # Learning
    learningRecord: LearningRecord!

    # Recommendation questions
    getThreadRecommendationQuestions(threadId: Int!): RecommendedQuestionsTask!
    getProjectRecommendationQuestions: RecommendedQuestionsTask!
    instantRecommendedQuestions(taskId: String!): RecommendedQuestionsTask!

    # Dashboard
    dashboardItems: [DashboardItem!]!
    dashboard: DetailedDashboard!

    # SQL Pairs
    sqlPairs: [SqlPair]!
    # Instructions
    instructions: [Instruction]!

    # Api History
    apiHistory(
      filter: ApiHistoryFilterInput
      pagination: ApiHistoryPaginationInput!
    ): ApiHistoryPaginatedResponse!

    # Model Set Snapshots (KDAPT)
    listModelSetSnapshots(projectId: Int): [ModelSetSnapshot!]!
  }

  type Mutation {
    # On Boarding Steps
    saveDataSource(data: DataSourceInput!): DataSource!
    startSampleDataset(data: SampleDatasetInput!): JSON!
    saveTables(data: SaveTablesInput!): JSON!
    saveRelations(data: SaveRelationInput!): JSON!
    deploy(force: Boolean): JSON!

    # Modeling Page
    createModel(data: CreateModelInput!): JSON!
    updateModel(where: ModelWhereInput!, data: UpdateModelInput!): JSON!
    deleteModel(where: ModelWhereInput!): Boolean!
    previewModelData(where: WhereIdInput!): JSON!
    triggerDataSourceDetection: Boolean!
    resolveSchemaChange(where: ResolveSchemaChangeWhereInput!): Boolean!

    # Metadata
    updateModelMetadata(
      where: ModelWhereInput!
      data: UpdateModelMetadataInput!
    ): Boolean!
    updateViewMetadata(
      where: ViewWhereUniqueInput!
      data: UpdateViewMetadataInput!
    ): Boolean!

    # Relation
    createRelation(data: RelationInput!): JSON!
    updateRelation(data: UpdateRelationInput!, where: WhereIdInput!): JSON!
    deleteRelation(where: WhereIdInput!): Boolean!

    # Calculated field
    createCalculatedField(data: CreateCalculatedFieldInput!): JSON!
    updateCalculatedField(
      where: UpdateCalculatedFieldWhere!
      data: UpdateCalculatedFieldInput!
    ): JSON!
    deleteCalculatedField(where: UpdateCalculatedFieldWhere): Boolean!
    validateCalculatedField(
      data: ValidateCalculatedFieldInput!
    ): CalculatedFieldValidationResponse!
    generateCalculatedFieldExpression(
      data: GenerateCalculatedFieldExpressionInput!
    ): GenerateCalculatedFieldExpressionResponse!

    # View
    createView(data: CreateViewInput!): ViewInfo!
    deleteView(where: ViewWhereUniqueInput!): Boolean!
    previewViewData(where: PreviewViewDataInput!): JSON!
    validateView(data: ValidateViewInput!): ViewValidationResponse!

    # Ask
    createAskingTask(data: AskingTaskInput!): Task!
    cancelAskingTask(taskId: String!): Boolean!
    rerunAskingTask(responseId: Int!): Task!

    # Thread
    createThread(data: CreateThreadInput!): Thread!
    updateThread(
      where: ThreadUniqueWhereInput!
      data: UpdateThreadInput!
    ): Thread!
    deleteThread(where: ThreadUniqueWhereInput!): Boolean!

    # Thread Settings and Cache
    setThreadSettings(
      threadId: Int!
      data: UpdateThreadSettingsInput!
    ): ThreadSettings!
    refreshThreadCache(threadId: Int!): ThreadResponse!

    # Thread Response
    createThreadResponse(
      threadId: Int!
      data: CreateThreadResponseInput!
    ): ThreadResponse!
    updateThreadResponse(
      where: ThreadResponseUniqueWhereInput!
      data: UpdateThreadResponseInput!
    ): ThreadResponse!
    previewData(where: PreviewDataInput!): JSON!
    previewBreakdownData(where: PreviewDataInput!): JSON!

    "Fetch all rows for a thread response's SQL (no 500-row preview cap). Used by the Full Report tab. Same shape as previewData."
    fullRecords(responseId: Int!): JSON!

    "Pre-flight COUNT(*) on a thread response's SQL — used to drive the records-fetch progress bar. Returns { count: Int }."
    countRecords(responseId: Int!): JSON!

    # Generate Thread Response Breakdown
    generateThreadResponseBreakdown(responseId: Int!): ThreadResponse!

    # Generate Thread Response Answer
    generateThreadResponseAnswer(responseId: Int!): ThreadResponse!

    # Generate Thread Response Chart
    generateThreadResponseChart(responseId: Int!): ThreadResponse!

    # Generate Thread Response New Chart
    generateThreadResponseNewChart(responseId: Int!): ThreadResponse!

    "Kick off the Full Report pipeline against all rows. Persists results into thread_response.full_report_detail."
    generateThreadResponseFullReport(responseId: Int!): ThreadResponse!

    "Kick off the Drill Down AI suggestion (reuses /v1/pivot-suggestions). Persists into thread_response.drill_down_detail."
    generateThreadResponseDrillDown(responseId: Int!): ThreadResponse!

    "Refine the current drill-down pivot config via a free-form hint. Calls /v1/drill-down-adjustments; on FINISHED overwrites drill_down_detail.pivotConfig."
    adjustThreadResponseDrillDown(
      responseId: Int!
      data: AdjustDrillDownInput!
    ): ThreadResponse!

    "Persist a user-edited pivot config + drill stack (no AI call). Used when the user edits the config panel or pushes/pops the drill stack."
    updateThreadResponseDrillDownConfig(
      responseId: Int!
      pivotConfig: JSON!
      drillStack: JSON
    ): ThreadResponse!

    "Seed a FINISHED drill_down_detail from a saved drill-down's pivot config + drill stack (no AI call). Used when opening a saved drill-down so the LLM pivot-suggestion pipeline is not re-run."
    restoreThreadResponseDrillDown(
      responseId: Int!
      pivotConfig: JSON!
      drillStack: JSON
    ): ThreadResponse!

    "Kick off an AI pivot-layout suggestion for the given thread response. Returns a queryId the client polls via pivotSuggestionResult."
    generatePivotSuggestion(responseId: Int!): GeneratePivotSuggestionResponse!

    # Generate Thread Response Forecast (darts-prediction probabilistic fan chart)
    generateThreadResponseForecast(
      responseId: Int!
      data: GenerateForecastInput!
    ): ThreadResponse!

    # Adjust Thread Response Chart
    adjustThreadResponseChart(
      responseId: Int!
      data: AdjustThreadResponseChartInput!
    ): ThreadResponse!

    # Adjust Thread Response New Chart
    adjustThreadResponseNewChart(
      responseId: Int!
      data: AdjustThreadResponseChartInput!
    ): ThreadResponse!

    # Adjustment
    adjustThreadResponse(
      responseId: Int!
      data: AdjustThreadResponseInput!
    ): ThreadResponse!
    cancelAdjustmentTask(taskId: String!): Boolean!
    rerunAdjustmentTask(responseId: Int!): Boolean!

    # Settings
    resetCurrentProject: Boolean!
    updateCurrentProject(data: UpdateCurrentProjectInput!): Boolean!
    updateDataSource(data: UpdateDataSourceInput!): DataSource!

    # preview
    previewSql(data: PreviewSQLDataInput): JSON!

    # Learning
    saveLearningRecord(data: SaveLearningRecordInput!): LearningRecord!

    # Recommendation questions
    generateThreadRecommendationQuestions(threadId: Int!): Boolean!
    generateProjectRecommendationQuestions: Boolean!
    "KDAPT: append more recommended questions to the project's existing batch (deduped by question text)."
    addProjectRecommendationQuestions: Boolean!
    createInstantRecommendedQuestions(
      data: InstantRecommendedQuestionsInput!
    ): Task!

    # Dashboard
    updateDashboardItemLayouts(
      data: UpdateDashboardItemLayoutsInput!
    ): [DashboardItem!]!
    createDashboardItem(data: CreateDashboardItemInput!): DashboardItem!
    updateDashboardItem(
      where: DashboardItemWhereInput!
      data: UpdateDashboardItemInput!
    ): DashboardItem!
    deleteDashboardItem(where: DashboardItemWhereInput!): Boolean!
    previewItemSQL(data: PreviewItemSQLInput!): PreviewItemResponse!
    setDashboardSchedule(data: SetDashboardScheduleInput!): Dashboard!

    # SQL Pairs
    createSqlPair(data: CreateSqlPairInput!): SqlPair!
    updateSqlPair(
      where: SqlPairWhereUniqueInput!
      data: UpdateSqlPairInput!
    ): SqlPair!
    deleteSqlPair(where: SqlPairWhereUniqueInput!): Boolean!
    generateQuestion(data: GenerateQuestionInput!): String!
    modelSubstitute(data: ModelSubstituteInput!): String!
    # Instructions
    createInstruction(data: CreateInstructionInput!): Instruction!
    updateInstruction(
      where: InstructionWhereInput!
      data: UpdateInstructionInput!
    ): Instruction!
    deleteInstruction(where: InstructionWhereInput!): Boolean!

    # Report Templates
    createReportTemplate(data: CreateReportTemplateInput!): ReportTemplate!
    updateReportTemplate(
      where: ReportTemplateWhereInput!
      data: UpdateReportTemplateInput!
    ): ReportTemplate!
    deleteReportTemplate(where: ReportTemplateWhereInput!): Boolean!
    duplicateReportTemplate(where: ReportTemplateWhereInput!): ReportTemplate!

    # Model Set Snapshots (KDAPT)
    restoreModelSetFromSnapshot(
      data: RestoreModelSetSnapshotInput!
    ): ModelSetRestoreResult!
    deleteModelSetSnapshot(filename: String!): Boolean!
    uploadModelSetSnapshot(
      data: UploadModelSetSnapshotInput!
    ): ModelSetSnapshot!
  }

  # Report Templates
  type ReportTemplate {
    id: Int!
    projectId: Int!
    name: String!
    isBuiltIn: Boolean!
    config: JSON!
    createdAt: String
    updatedAt: String
  }

  input CreateReportTemplateInput {
    name: String!
    config: JSON!
  }

  input UpdateReportTemplateInput {
    name: String
    config: JSON
  }

  input ReportTemplateWhereInput {
    id: Int!
  }

  extend type Query {
    reportTemplates: [ReportTemplate!]!
    reportTemplate(where: ReportTemplateWhereInput!): ReportTemplate!
  }

  # Saved Reports
  type SavedReport {
    id: Int!
    projectId: Int!
    name: String!
    description: String
    threadResponseId: Int!
    templateId: Int!
    template: ReportTemplate
    createdAt: String!
    updatedAt: String!
  }

  input CreateSavedReportInput {
    name: String!
    description: String
    threadResponseId: Int!
    templateId: Int!
  }

  input UpdateSavedReportInput {
    name: String
    description: String
    templateId: Int
  }

  input SavedReportWhereInput {
    id: Int!
  }

  extend type Query {
    savedReports: [SavedReport!]!
    savedReport(where: SavedReportWhereInput!): SavedReport!
  }

  extend type Mutation {
    createSavedReport(data: CreateSavedReportInput!): SavedReport!
    updateSavedReport(
      where: SavedReportWhereInput!
      data: UpdateSavedReportInput!
    ): SavedReport!
    deleteSavedReport(where: SavedReportWhereInput!): Boolean!
  }

  # Saved Full Reports — records-based reports with AI-generated structured
  # answer. The structured answer itself is regenerated against latest data
  # on each recall; only the user's grouping snapshot + rows-per-page are
  # persisted.
  type SavedFullReport {
    id: Int!
    projectId: Int!
    name: String!
    description: String
    threadResponseId: Int!
    "{ groupBy: string[], subtotalColumns: string[] } — applied on recall to override AI suggested_groupings."
    groupByConfig: JSON
    "User's saved rows-per-page; null = use renderer default."
    rowsPerPage: Int
    createdAt: String!
    updatedAt: String!
  }

  input CreateSavedFullReportInput {
    name: String!
    description: String
    threadResponseId: Int!
    groupByConfig: JSON
    rowsPerPage: Int
  }

  input UpdateSavedFullReportInput {
    name: String
    description: String
    groupByConfig: JSON
    rowsPerPage: Int
  }

  input SavedFullReportWhereInput {
    id: Int!
  }

  extend type Query {
    savedFullReports: [SavedFullReport!]!
    savedFullReport(where: SavedFullReportWhereInput!): SavedFullReport!
  }

  extend type Mutation {
    createSavedFullReport(data: CreateSavedFullReportInput!): SavedFullReport!
    updateSavedFullReport(
      where: SavedFullReportWhereInput!
      data: UpdateSavedFullReportInput!
    ): SavedFullReport!
    deleteSavedFullReport(where: SavedFullReportWhereInput!): Boolean!
  }

  # ============================================================
  # Drill Down — adjustment input + saved-drill-down CRUD
  # ============================================================

  input AdjustDrillDownInput {
    hint: String!
    priorPivotConfig: JSON!
  }

  "Saved snapshot of a drill-down. The source SQL lives on the linked thread_response; AI pivot suggestion is regenerated on each recall, but the saved pivotConfig + drillStack are applied on top."
  type SavedDrillDown {
    id: Int!
    projectId: Int!
    name: String!
    description: String
    threadResponseId: Int!
    "{ rows, cols, values: [{field, aggregation}], totals } — applied on recall to override AI suggestedPivotConfig."
    pivotConfig: JSON!
    "[{ dimensionKey, filterValue, label }] — applied on recall to restore the drill path."
    drillStack: JSON
    "User's saved rows-per-page; null = use renderer default."
    rowsPerPage: Int
    createdAt: String!
    updatedAt: String!
  }

  input CreateSavedDrillDownInput {
    name: String!
    description: String
    threadResponseId: Int!
    pivotConfig: JSON!
    drillStack: JSON
    rowsPerPage: Int
  }

  input UpdateSavedDrillDownInput {
    name: String
    description: String
    pivotConfig: JSON
    drillStack: JSON
    rowsPerPage: Int
  }

  input SavedDrillDownWhereInput {
    id: Int!
  }

  extend type Query {
    savedDrillDowns: [SavedDrillDown!]!
    savedDrillDown(where: SavedDrillDownWhereInput!): SavedDrillDown!
  }

  extend type Mutation {
    createSavedDrillDown(data: CreateSavedDrillDownInput!): SavedDrillDown!
    updateSavedDrillDown(
      where: SavedDrillDownWhereInput!
      data: UpdateSavedDrillDownInput!
    ): SavedDrillDown!
    deleteSavedDrillDown(where: SavedDrillDownWhereInput!): Boolean!
  }

  # ============================================================
  # KDAPT multi-model + auth/RBAC additions
  # ============================================================

  type AuthUser {
    id: Int!
    externalId: String!
    email: String!
    fullName: String
    isAdmin: Boolean!
    status: String!
    lastActiveProjectId: Int
  }

  type AuthLoginResult {
    accessToken: String!
    expiresAt: String!
    user: AuthUser!
  }

  input AuthSignupInput {
    email: String!
    password: String!
    fullName: String
  }

  input AuthLoginInput {
    email: String!
    password: String!
  }

  input ChangePasswordInput {
    currentPassword: String!
    newPassword: String!
  }

  type Role {
    id: Int!
    name: String!
    description: String
    isBuiltIn: Boolean!
  }

  type MyAccess {
    modelSetId: Int
    roleName: String
    permissions: [String!]!
  }

  type UserRoleAssignment {
    projectId: Int!
    roleName: String!
  }

  type UserWithRoles {
    id: Int!
    externalId: String!
    email: String!
    fullName: String
    isAdmin: Boolean!
    status: String!
    roles: [UserRoleAssignment!]!
  }

  type ProjectMember {
    id: Int!
    userId: Int!
    projectId: Int!
    roleId: Int!
    roleName: String!
  }

  input InviteUserInput {
    email: String!
    password: String!
    fullName: String
    isAdmin: Boolean
  }

  input AssignRoleInput {
    userId: Int!
    projectId: Int!
    roleName: String!
  }

  input RemoveRoleWhereInput {
    userId: Int!
    projectId: Int!
  }

  input UserWhereInput {
    id: Int!
  }

  type DataSourceRecord {
    id: Int!
    displayName: String!
    type: DataSourceName!
    connectionInfo: JSON
    version: String
    sampleDataset: String
  }

  input CreateDataSourceInput {
    displayName: String!
    type: DataSourceName!
    connectionInfo: JSON!
    version: String
    sampleDataset: String
  }

  input UpdateDataSourceInput {
    displayName: String
    connectionInfo: JSON
    version: String
  }

  input DataSourceWhereInput {
    id: Int!
  }

  type ModelSet {
    id: Int!
    displayName: String!
    catalog: String
    schema: String
    language: String
    dataSourceId: Int
    dataSource: DataSourceRecord
    createdByUserId: Int
    createdAt: String
    updatedAt: String
  }

  input CreateModelSetInput {
    displayName: String!
    catalog: String
    schema: String
    dataSourceId: Int!
  }

  input RenameModelSetInput {
    displayName: String!
  }

  input ModelSetWhereInput {
    id: Int!
  }

  extend type Query {
    me: AuthUser
    listModelSets: [ModelSet!]!
    modelSet(id: Int!): ModelSet
    activeModelSet: ModelSet
    listDataSources: [DataSourceRecord!]!
    dataSource(id: Int!): DataSourceRecord
    listUsers: [UserWithRoles!]!
    listRoles: [Role!]!
    myAccess: MyAccess!
    listProjectMembers(projectId: Int!): [ProjectMember!]!
  }

  extend type Mutation {
    signup(data: AuthSignupInput!): AuthUser!
    login(data: AuthLoginInput!): AuthLoginResult!
    logout: Boolean!
    changePassword(data: ChangePasswordInput!): Boolean!

    createModelSet(data: CreateModelSetInput!): ModelSet!
    renameModelSet(
      where: ModelSetWhereInput!
      data: RenameModelSetInput!
    ): ModelSet!
    deleteModelSet(where: ModelSetWhereInput!): Boolean!
    setActiveModelSet(id: Int!): ModelSet

    createDataSource(data: CreateDataSourceInput!): DataSourceRecord!
    updateDataSourceCredentials(
      where: DataSourceWhereInput!
      data: UpdateDataSourceInput!
    ): DataSourceRecord!
    deleteDataSource(where: DataSourceWhereInput!): Boolean!
    "Removes data_source rows that no Model references. Returns the number deleted."
    cleanupOrphanedDataSources: Int!

    inviteUser(data: InviteUserInput!): AuthUser!
    assignRole(data: AssignRoleInput!): ProjectMember!
    removeRole(where: RemoveRoleWhereInput!): Boolean!
    deleteUser(where: UserWhereInput!): Boolean!
  }
`;
