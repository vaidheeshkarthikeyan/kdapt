const BUILT_IN_TEMPLATES = [
  {
    name: 'Executive Summary',
    config: {
      version: 1,
      theme: {
        primaryColor: '#1890ff',
        fontFamily: 'sans-serif',
        fontSize: 'lg',
        pageSize: 'A4',
        orientation: 'portrait',
        headerBgColor: '#003a8c',
        showPageNumbers: true,
        showGeneratedAt: true,
      },
      sections: [
        { id: 'exec-s1', type: 'HEADING', order: 0, visible: true, config: { text: '{{question}}', level: 1 } },
        { id: 'exec-s2', type: 'METRIC_CARD', order: 1, visible: true, config: { valueColumn: '', rowIndex: 0, label: 'Key Result', format: 'number' } },
        { id: 'exec-s3', type: 'AI_ANSWER', order: 2, visible: true, config: { includeRowCount: true } },
        { id: 'exec-s4', type: 'CHART_ECHARTS', order: 3, visible: true, config: { height: 320 } },
        { id: 'exec-s5', type: 'DIVIDER', order: 4, visible: true, config: { style: 'solid' } },
        { id: 'exec-s6', type: 'DATA_TABLE', order: 5, visible: true, config: { maxRows: 10, showColumnTypes: false, striped: true } },
      ],
      metadata: { description: 'One-page executive summary with KPI, narrative, chart, and top-10 data table.', tags: ['executive', 'summary', 'kpi'] },
    },
  },
  {
    name: 'Data Analysis',
    config: {
      version: 1,
      theme: {
        primaryColor: '#52c41a',
        fontFamily: 'sans-serif',
        fontSize: 'md',
        pageSize: 'A4',
        orientation: 'landscape',
        headerBgColor: '#135200',
        showPageNumbers: true,
        showGeneratedAt: true,
      },
      sections: [
        { id: 'da-s1', type: 'HEADING', order: 0, visible: true, config: { text: 'Data Analysis: {{question}}', level: 1 } },
        { id: 'da-s2', type: 'AI_ANSWER', order: 1, visible: true, config: { includeRowCount: true } },
        { id: 'da-s3', type: 'CHART_VISX', order: 2, visible: true, config: { height: 360, defaultStyle: 'BAR' } },
        { id: 'da-s4', type: 'DATA_TABLE', order: 3, visible: true, config: { maxRows: 100, showColumnTypes: true, striped: true } },
        { id: 'da-s5', type: 'HEADING', order: 4, visible: true, config: { text: 'SQL Query', level: 3 } },
        { id: 'da-s6', type: 'SQL_BLOCK', order: 5, visible: true, config: { formatted: true } },
      ],
      metadata: { description: 'Full analysis with Visx chart, complete data table, and SQL.', tags: ['analysis', 'data', 'sql'] },
    },
  },
  {
    name: 'KPI Dashboard',
    config: {
      version: 1,
      theme: {
        primaryColor: '#722ed1',
        fontFamily: 'sans-serif',
        fontSize: 'lg',
        pageSize: 'LETTER',
        orientation: 'landscape',
        headerBgColor: '#391085',
        showPageNumbers: false,
        showGeneratedAt: true,
      },
      sections: [
        { id: 'kpi-s1', type: 'HEADING', order: 0, visible: true, config: { text: 'KPI Report', level: 1 } },
        { id: 'kpi-s2', type: 'METRIC_CARD', order: 1, visible: true, config: { valueColumn: '', rowIndex: 0, label: 'Primary KPI', format: 'number' } },
        { id: 'kpi-s3', type: 'CHART_ECHARTS', order: 2, visible: true, config: { height: 400 } },
        { id: 'kpi-s4', type: 'AI_ANSWER', order: 3, visible: true, config: { includeRowCount: false, maxChars: 600 } },
      ],
      metadata: { description: 'Concise KPI report with single metric card and ECharts visualization.', tags: ['kpi', 'dashboard', 'metrics'] },
    },
  },
  {
    name: 'Detailed Report',
    config: {
      version: 1,
      theme: {
        primaryColor: '#fa8c16',
        fontFamily: 'serif',
        fontSize: 'md',
        pageSize: 'A4',
        orientation: 'portrait',
        headerBgColor: '#612500',
        showPageNumbers: true,
        showGeneratedAt: true,
      },
      sections: [
        { id: 'det-s1', type: 'HEADING', order: 0, visible: true, config: { text: '{{question}}', level: 1 } },
        { id: 'det-s2', type: 'HEADING', order: 1, visible: true, config: { text: 'Executive Summary', level: 2 } },
        { id: 'det-s3', type: 'AI_ANSWER', order: 2, visible: true, config: { includeRowCount: true } },
        { id: 'det-s4', type: 'HEADING', order: 3, visible: true, config: { text: 'Visualization', level: 2 } },
        { id: 'det-s5', type: 'CHART_ECHARTS', order: 4, visible: true, config: { height: 300 } },
        { id: 'det-s6', type: 'DIVIDER', order: 5, visible: true, config: { style: 'solid' } },
        { id: 'det-s7', type: 'HEADING', order: 6, visible: true, config: { text: 'Full Dataset', level: 2 } },
        { id: 'det-s8', type: 'DATA_TABLE', order: 7, visible: true, config: { maxRows: 200, showColumnTypes: true, striped: false } },
        { id: 'det-s9', type: 'HEADING', order: 8, visible: true, config: { text: 'Source Query', level: 3 } },
        { id: 'det-s10', type: 'SQL_BLOCK', order: 9, visible: true, config: { formatted: true, maxLines: 50 } },
      ],
      metadata: { description: 'Multi-section formal report with full dataset and source SQL.', tags: ['detailed', 'formal', 'complete'] },
    },
  },
];

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.up = async function (knex) {
  await knex.schema.createTable('report_template', (table) => {
    table.increments('id').primary();
    table.integer('project_id').notNullable().comment('Reference to project.id');
    table.string('name').notNullable().comment('Display name of this template');
    table.boolean('is_built_in').notNullable().defaultTo(false).comment('True for seeded system templates that cannot be deleted');
    table.jsonb('config').notNullable().comment('ReportTemplateConfig JSONB: version, sections, theme, metadata');

    table.foreign('project_id').references('id').inTable('project').onDelete('CASCADE');
    table.index(['project_id', 'is_built_in']);
    table.timestamps(true, true);
  });

  // Seed built-in templates for all existing projects
  const projects = await knex('project').select('id');
  if (projects.length === 0) return;

  const rows = projects.flatMap((p) =>
    BUILT_IN_TEMPLATES.map((t) => ({
      project_id: p.id,
      name: t.name,
      is_built_in: true,
      config: JSON.stringify(t.config),
    })),
  );

  await knex('report_template').insert(rows);
};

/**
 * @param { import("knex").Knex } knex
 * @returns { Promise<void> }
 */
exports.down = function (knex) {
  return knex.schema.dropTableIfExists('report_template');
};
