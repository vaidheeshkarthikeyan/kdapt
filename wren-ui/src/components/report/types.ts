// Shared types for the report system (UI side).
// The canonical source of template config types is
// src/apollo/server/data/reportTemplates.ts — these re-export for UI use.

export type { ReportTemplate } from '@server/repositories/reportTemplateRepository';

export type {
  ReportTemplateConfig,
  ReportTheme,
  ReportFontFamily,
  ReportFontSize,
  ReportSection,
  ReportSectionType,
  HeadingSectionConfig,
  AiAnswerSectionConfig,
  DataTableSectionConfig,
  DataTableAggregationFn,
  DataTableColumnFormat,
  DataTableColumnOverride,
  DataTablePivotValue,
  DataTablePivotTotals,
  DataTablePivotConfig,
  ChartEChartsSectionConfig,
  ChartVisxSectionConfig,
  SqlBlockSectionConfig,
  MetricCardSectionConfig,
  DividerSectionConfig,
  SpacerSectionConfig,
  CustomTextSectionConfig,
} from '@server/data/reportTemplates';

// The assembled runtime data passed to every renderer
export interface ReportData {
  question: string;
  sql: string;
  answerMarkdown: string;
  numRowsUsedInLLM: number;
  echartsOption: Record<string, any> | null;
  visxChartDetail: any | null; // ThreadResponseNewChartDetail
  columns: Array<{
    name: string;
    type?: string;
    // Optional explicit money classification from the model/MDL/AI. When
    // absent, formatters fall back to the name + sibling heuristic.
    semanticType?: string | null;
    currency?: string | null;
  }>;
  rows: Array<Array<any>>;
  rowsAsObjects: Array<Record<string, any>>;
  generatedAt: string;
}
