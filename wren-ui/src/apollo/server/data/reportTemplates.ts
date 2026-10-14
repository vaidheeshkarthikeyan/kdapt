// Built-in report templates seeded for every project.
// Imported by the DB migration to seed initial data.

export type ReportFontFamily =
  | 'sans-serif'
  | 'serif'
  | 'mono'
  | 'inter'
  | 'roboto'
  | 'georgia'
  | 'arial'
  | 'times'
  | 'verdana'
  | 'garamond';

export type ReportFontSize = 'xs' | 'sm' | 'md' | 'lg' | 'xl' | 'xxl';

export interface ReportTheme {
  primaryColor: string;
  fontFamily: ReportFontFamily;
  fontSize: ReportFontSize;
  pageSize: 'A4' | 'LETTER';
  orientation: 'portrait' | 'landscape';
  headerBgColor: string;
  showPageNumbers: boolean;
  showGeneratedAt: boolean;
  logoUrl?: string;
}

export type ReportSectionType =
  | 'HEADING'
  | 'AI_ANSWER'
  | 'DATA_TABLE'
  | 'CHART_ECHARTS'
  | 'CHART_VISX'
  | 'SQL_BLOCK'
  | 'METRIC_CARD'
  | 'DIVIDER'
  | 'SPACER'
  | 'CUSTOM_TEXT';

export interface BaseSection {
  id: string;
  type: ReportSectionType;
  visible: boolean;
  order: number;
  label?: string;
}

export interface HeadingSectionConfig {
  text: string; // supports {{question}} token
  level: 1 | 2 | 3;
  color?: string; // overrides theme default for this heading
  fontFamily?: ReportFontFamily; // overrides theme default for this heading
  bold?: boolean; // default true for level<=2
  italic?: boolean;
}

export interface AiAnswerSectionConfig {
  includeRowCount: boolean;
  maxChars?: number;
}

export type DataTableAggregationFn =
  | 'sum'
  | 'avg'
  | 'min'
  | 'max'
  | 'count'
  | 'countDistinct';

export type DataTableColumnFormat =
  | 'auto'
  | 'number'
  | 'decimal'
  | 'percent'
  | 'currency'
  | 'date'
  | 'datetime'
  | 'text';

export interface DataTableColumnOverride {
  label?: string;
  hidden?: boolean;
  format?: DataTableColumnFormat;
  decimalPlaces?: number;
  prefix?: string;
  suffix?: string;
  align?: 'left' | 'right' | 'center';
}

export interface DataTablePivotValue {
  field: string;
  aggregation: DataTableAggregationFn;
}

export interface DataTablePivotTotals {
  rowGrandTotals?: boolean;
  rowSubTotals?: boolean;
  colGrandTotals?: boolean;
  colSubTotals?: boolean;
}

export interface DataTablePivotConfig {
  rows: string[];
  cols: string[];
  values: DataTablePivotValue[];
  totals?: DataTablePivotTotals;
}

export interface DataTableSectionConfig {
  // Core display
  maxRows: number;
  showColumnTypes: boolean;
  striped: boolean;
  columnOverrides?: Record<string, DataTableColumnOverride>;

  // Display mode — defaults to 'flat' for back-compat with existing templates
  mode?: 'flat' | 'pivot';

  // Pivot-only; ignored when mode !== 'pivot'
  pivot?: DataTablePivotConfig;

  // Runtime interaction flags (all default true)
  enableSort?: boolean;
  enableFilter?: boolean;
  enableResize?: boolean;
  frozenRowHeader?: boolean;

  // Visual
  height?: number;
}

export interface ChartEChartsSectionConfig {
  height: number;
  theme?: 'light' | 'dark';
}

// "Visx" is a legacy name kept for back-compat with saved templates — the
// renderer is now @ant-design/plots / @ant-design/maps.
export type ChartVisxStyle =
  | 'BAR'
  | 'BAR_HORIZONTAL'
  | 'BAR_GROUPED'
  | 'BAR_STACKED'
  | 'LINE'
  | 'LINE_GROUPED'
  | 'AREA'
  | 'PIE'
  | 'DONUT'
  | 'SCATTER';

export type ChartAggregation =
  | 'sum'
  | 'avg'
  | 'min'
  | 'max'
  | 'count'
  | 'countDistinct';

export interface ChartVisxSectionConfig {
  height: number;
  defaultStyle: ChartVisxStyle;
  xAxis?: string;
  yAxis?: string;
  seriesField?: string;
  aggregation?: ChartAggregation;
  /** Optional CSS color string for single-series charts. */
  color?: string;
}

export interface SqlBlockSectionConfig {
  formatted: boolean;
  maxLines?: number;
}

export interface MetricCardSectionConfig {
  valueColumn: string;
  rowIndex: number;
  label: string;
  format?: 'number' | 'currency' | 'percent';
  prefix?: string;
  suffix?: string;
}

export interface DividerSectionConfig {
  style: 'solid' | 'dashed' | 'dotted';
  thickness?: number; // px, default 1
  color?: string; // hex, default #d9d9d9
}

export interface SpacerSectionConfig {
  height: number;
}

export interface CustomTextSectionConfig {
  markdown: string;
}

export type ReportSectionConfig =
  | HeadingSectionConfig
  | AiAnswerSectionConfig
  | DataTableSectionConfig
  | ChartEChartsSectionConfig
  | ChartVisxSectionConfig
  | SqlBlockSectionConfig
  | MetricCardSectionConfig
  | DividerSectionConfig
  | SpacerSectionConfig
  | CustomTextSectionConfig;

export interface ReportSection extends BaseSection {
  config: ReportSectionConfig;
}

export interface ReportTemplateConfig {
  version: 1;
  sections: ReportSection[];
  theme: ReportTheme;
  metadata: {
    description?: string;
    tags?: string[];
  };
}

export interface BuiltInTemplate {
  name: string;
  config: ReportTemplateConfig;
}

export const BUILT_IN_TEMPLATES: BuiltInTemplate[] = [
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
        {
          id: 'exec-s1',
          type: 'HEADING',
          order: 0,
          visible: true,
          config: { text: '{{question}}', level: 1 } as HeadingSectionConfig,
        },
        {
          id: 'exec-s2',
          type: 'METRIC_CARD',
          order: 1,
          visible: true,
          config: {
            valueColumn: '',
            rowIndex: 0,
            label: 'Key Result',
            format: 'number',
          } as MetricCardSectionConfig,
        },
        {
          id: 'exec-s3',
          type: 'AI_ANSWER',
          order: 2,
          visible: true,
          config: { includeRowCount: true } as AiAnswerSectionConfig,
        },
        {
          id: 'exec-s4',
          type: 'CHART_ECHARTS',
          order: 3,
          visible: true,
          config: { height: 320 } as ChartEChartsSectionConfig,
        },
        {
          id: 'exec-s5',
          type: 'DIVIDER',
          order: 4,
          visible: true,
          config: { style: 'solid' } as DividerSectionConfig,
        },
        {
          id: 'exec-s6',
          type: 'DATA_TABLE',
          order: 5,
          visible: true,
          config: {
            maxRows: 10,
            showColumnTypes: false,
            striped: true,
          } as DataTableSectionConfig,
        },
      ],
      metadata: {
        description:
          'One-page executive summary with KPI, narrative, chart, and top-10 data table.',
        tags: ['executive', 'summary', 'kpi'],
      },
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
        {
          id: 'da-s1',
          type: 'HEADING',
          order: 0,
          visible: true,
          config: {
            text: 'Data Analysis: {{question}}',
            level: 1,
          } as HeadingSectionConfig,
        },
        {
          id: 'da-s2',
          type: 'AI_ANSWER',
          order: 1,
          visible: true,
          config: { includeRowCount: true } as AiAnswerSectionConfig,
        },
        {
          id: 'da-s3',
          type: 'CHART_VISX',
          order: 2,
          visible: true,
          config: {
            height: 360,
            defaultStyle: 'BAR',
          } as ChartVisxSectionConfig,
        },
        {
          id: 'da-s4',
          type: 'DATA_TABLE',
          order: 3,
          visible: true,
          config: {
            maxRows: 100,
            showColumnTypes: true,
            striped: true,
          } as DataTableSectionConfig,
        },
        {
          id: 'da-s5',
          type: 'HEADING',
          order: 4,
          visible: true,
          config: { text: 'SQL Query', level: 3 } as HeadingSectionConfig,
        },
        {
          id: 'da-s6',
          type: 'SQL_BLOCK',
          order: 5,
          visible: true,
          config: { formatted: true } as SqlBlockSectionConfig,
        },
      ],
      metadata: {
        description:
          'Full analysis with Visx chart, complete data table, and SQL.',
        tags: ['analysis', 'data', 'sql'],
      },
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
        {
          id: 'kpi-s1',
          type: 'HEADING',
          order: 0,
          visible: true,
          config: { text: 'KPI Report', level: 1 } as HeadingSectionConfig,
        },
        {
          id: 'kpi-s2',
          type: 'METRIC_CARD',
          order: 1,
          visible: true,
          config: {
            valueColumn: '',
            rowIndex: 0,
            label: 'Primary KPI',
            format: 'number',
          } as MetricCardSectionConfig,
        },
        {
          id: 'kpi-s3',
          type: 'CHART_ECHARTS',
          order: 2,
          visible: true,
          config: { height: 400 } as ChartEChartsSectionConfig,
        },
        {
          id: 'kpi-s4',
          type: 'AI_ANSWER',
          order: 3,
          visible: true,
          config: {
            includeRowCount: false,
            maxChars: 600,
          } as AiAnswerSectionConfig,
        },
      ],
      metadata: {
        description:
          'Concise KPI report with single metric card and ECharts visualization.',
        tags: ['kpi', 'dashboard', 'metrics'],
      },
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
        {
          id: 'det-s1',
          type: 'HEADING',
          order: 0,
          visible: true,
          config: { text: '{{question}}', level: 1 } as HeadingSectionConfig,
        },
        {
          id: 'det-s2',
          type: 'HEADING',
          order: 1,
          visible: true,
          config: {
            text: 'Executive Summary',
            level: 2,
          } as HeadingSectionConfig,
        },
        {
          id: 'det-s3',
          type: 'AI_ANSWER',
          order: 2,
          visible: true,
          config: { includeRowCount: true } as AiAnswerSectionConfig,
        },
        {
          id: 'det-s4',
          type: 'HEADING',
          order: 3,
          visible: true,
          config: { text: 'Visualization', level: 2 } as HeadingSectionConfig,
        },
        {
          id: 'det-s5',
          type: 'CHART_ECHARTS',
          order: 4,
          visible: true,
          config: { height: 300 } as ChartEChartsSectionConfig,
        },
        {
          id: 'det-s6',
          type: 'DIVIDER',
          order: 5,
          visible: true,
          config: { style: 'solid' } as DividerSectionConfig,
        },
        {
          id: 'det-s7',
          type: 'HEADING',
          order: 6,
          visible: true,
          config: { text: 'Full Dataset', level: 2 } as HeadingSectionConfig,
        },
        {
          id: 'det-s8',
          type: 'DATA_TABLE',
          order: 7,
          visible: true,
          config: {
            maxRows: 200,
            showColumnTypes: true,
            striped: false,
          } as DataTableSectionConfig,
        },
        {
          id: 'det-s9',
          type: 'HEADING',
          order: 8,
          visible: true,
          config: { text: 'Source Query', level: 3 } as HeadingSectionConfig,
        },
        {
          id: 'det-s10',
          type: 'SQL_BLOCK',
          order: 9,
          visible: true,
          config: { formatted: true, maxLines: 50 } as SqlBlockSectionConfig,
        },
      ],
      metadata: {
        description:
          'Multi-section formal report with full dataset and source SQL.',
        tags: ['detailed', 'formal', 'complete'],
      },
    },
  },
];
