// Types for the Full Report feature (records-based, all rows considered).
// Shared between the HTML renderer (FullReportRenderer.tsx + siblings) and
// the PDF renderer (FullReportPdfDocument.tsx + siblings) so the layout
// math stays in one place.

export interface ColumnMeta {
  name: string;
  type: string;
}

export interface KPI {
  label: string;
  value: string;
  change?: string | null;
}

export interface StructuredAnswer {
  executive_summary: string;
  kpis: KPI[];
  key_findings: string[];
  narrative: string;
  recommendations: string[];
}

export interface SuggestedGroupings {
  primary?: string | null;
  secondary?: string | null;
  subtotal_columns: string[];
}

// What the user actually picked in the GroupByPicker. Drives pagination.
export interface GroupByConfig {
  // ordered list of group-by columns (length 0 = flat). breaks at level 0
  // mark new "page groups" — each new group-0 value starts a new page.
  groupBy: string[];
  // numeric columns to sum at each break level + grand total.
  subtotalColumns: string[];
}

export type FullReportData = {
  question: string;
  sql: string;
  rowCount: number;
  columns: ColumnMeta[];
  rows: any[][];
  structuredAnswer: StructuredAnswer;
  suggestedGroupings: SuggestedGroupings;
  generatedAt: string;
};

// ── Pagination engine output ────────────────────────────────────────────

export type RowKind = 'data' | 'subtotal' | 'grand_total' | 'group_header';

export interface RenderRow {
  kind: RowKind;
  // For 'data': the actual row values aligned to columns.
  // For 'subtotal'/'grand_total': sums for each subtotal column, others empty/null.
  values: (string | number | null)[];
  // Group-break level (0 = primary). Null for plain data rows / grand total.
  breakLevel?: number;
  // Label shown on subtotal/group header rows ("Subtotal — Northeast", etc.)
  label?: string;
}

export interface RenderPage {
  pageNumber: number;
  totalPages: number;
  rows: RenderRow[];
}
