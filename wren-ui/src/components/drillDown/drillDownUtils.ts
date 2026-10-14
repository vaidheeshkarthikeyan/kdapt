// Pure helpers for the Drill Down feature. Shared across DrillDownView,
// DrillDownPivotSheet, DrillDownConfigPanel, and DrillDownBreadcrumb so the
// drill semantics live in one place.

import type {
  DataTablePivotConfig,
  DataTablePivotValue,
  DataTablePivotTotals,
  DataTableAggregationFn,
} from '@/components/report/types';
import { collectDateColumns } from '@/utils/dateFormat';

// Re-export the canonical pivot config shape under Drill-Down-flavored names
// so call sites read naturally without losing type compatibility with the
// existing pivot infrastructure (pivotUtils.ts / S2DataTable.tsx).
export type DrillDownPivotConfig = DataTablePivotConfig;
export type DrillDownPivotValue = DataTablePivotValue;
export type DrillDownPivotTotals = DataTablePivotTotals;
export type DrillDownAggregationFn = DataTableAggregationFn;

// One step of the drill stack. `dimensionKey` is the column name (must
// appear in the current pivotConfig.rows or cols); `filterValue` is the
// concrete value the user drilled into; `label` is a display string for
// the breadcrumb (typically the same as filterValue but kept separate so
// formatters can override).
export interface DrillStackEntry {
  dimensionKey: string;
  filterValue: string | number | null;
  label: string;
}

// Mirrors the JSONB stored in thread_response.drill_down_detail. Kept here
// (rather than imported from the GraphQL generated types) so this file
// stays self-contained and unit-testable without an Apollo dependency.
export interface DrillDownDetail {
  queryId?: string | null;
  status:
    | 'FETCHING'
    | 'GENERATING'
    | 'FINISHED'
    | 'FAILED'
    | 'STOPPED'
    | null;
  rowCount?: number | null;
  truncated?: boolean | null;
  aggregatesSummary?: Record<string, any> | null;
  suggestedPivotConfig?: DrillDownPivotConfig | null;
  reasoning?: string | null;
  description?: string | null;
  pivotConfig?: DrillDownPivotConfig | null;
  drillStack?: DrillStackEntry[] | null;
  error?: { code?: string; message?: string } | null;
}

// Default page size for the AntD Table inside DrillDownPivotSheet. Matches
// the saved_drill_down.rows_per_page schema default so a freshly opened
// drill-down lines up with what's persisted.
export const DEFAULT_ROWS_PER_PAGE = 50;

// Apply the drill stack as conjunctive predicates over the local row set.
// Cheaper than re-running SQL: we already have the rows client-side, and
// the drill stack rarely exceeds a handful of entries. Returns a new
// array; never mutates the input.
//
// NOTE: matching uses loose equality (==) so the breadcrumb's stringified
// label can match a numeric cell, and vice-versa. If the columns include
// nullable values, a stack entry with filterValue=null matches null/undefined.
export function applyDrillStack(
  rows: Array<Record<string, any>>,
  stack: DrillStackEntry[] | null | undefined,
): Array<Record<string, any>> {
  if (!stack || stack.length === 0) return rows;
  return rows.filter((row) =>
    stack.every((entry) => {
      const v = row[entry.dimensionKey];
      if (entry.filterValue === null) return v === null || v === undefined;
      // eslint-disable-next-line eqeqeq
      return v == entry.filterValue;
    }),
  );
}

// Immutable push onto the drill stack. Used when the user clicks
// "Drill into" on a group row.
export function pushDrillStack(
  stack: DrillStackEntry[] | null | undefined,
  entry: DrillStackEntry,
): DrillStackEntry[] {
  return [...(stack ?? []), entry];
}

// Immutable pop-to: truncate the stack so the result has `targetLength`
// entries. Use targetLength=0 to reset to "Home". Negative or
// out-of-range values are clamped.
export function popDrillStackTo(
  stack: DrillStackEntry[] | null | undefined,
  targetLength: number,
): DrillStackEntry[] {
  const s = stack ?? [];
  const clamped = Math.max(0, Math.min(targetLength, s.length));
  return s.slice(0, clamped);
}

// Resolve the pivot config to render with. On the very first FINISHED of
// a fresh drill, the background tracker has already seeded pivotConfig
// from suggestedPivotConfig; this helper is a defensive fallback in case
// a frontend reads the detail mid-flight.
export function resolvePivotConfig(
  detail: DrillDownDetail | null | undefined,
): DrillDownPivotConfig | null {
  if (!detail) return null;
  return detail.pivotConfig ?? detail.suggestedPivotConfig ?? null;
}

// True when the AI side has finished and produced a usable pivot config.
// Equivalent to `status === 'FINISHED' && pivotConfig?.rows.length > 0`
// but centralized so call sites stay consistent.
export function isDrillDownReady(
  detail: DrillDownDetail | null | undefined,
): boolean {
  if (!detail || detail.status !== 'FINISHED') return false;
  const cfg = resolvePivotConfig(detail);
  return !!(cfg && cfg.rows && cfg.rows.length > 0 && cfg.values && cfg.values.length > 0);
}

// Convert an S2 row-cell click into a drill stack entry. S2's
// `TargetCellInfo.viewMeta` has `rowQuery` (object keyed by row-dimension
// name → value) for cells in pivot mode. When the click is on a leaf row
// cell, rowQuery contains one entry per pivotConfig.rows level up to and
// including the clicked level.
//
// Returns null when the click is on a column header, totals/subtotal row,
// or anywhere we can't unambiguously infer a (dimension, value) pair.
export function inferDrillTargetFromS2Cell(
  rowQuery: Record<string, any> | null | undefined,
  pivotConfig: DrillDownPivotConfig | null,
  options: { formatLabel?: (dim: string, value: any) => string } = {},
): DrillStackEntry | null {
  if (!rowQuery || !pivotConfig?.rows || pivotConfig.rows.length === 0) {
    return null;
  }
  // The deepest (last) row dimension present in the rowQuery is the cell's
  // own dimension; outer dimensions are ancestors that S2 includes for
  // hierarchical context.
  const dim = [...pivotConfig.rows]
    .reverse()
    .find((d) => Object.prototype.hasOwnProperty.call(rowQuery, d));
  if (!dim) return null;

  const value = rowQuery[dim];
  if (value === undefined) return null;

  const labelFn =
    options.formatLabel ?? ((_d: string, v: any) => String(v ?? ''));

  return {
    dimensionKey: dim,
    filterValue:
      value === null
        ? null
        : typeof value === 'number' || typeof value === 'string'
          ? value
          : String(value),
    label: labelFn(dim, value),
  };
}

// Convert a row-as-array dataset (the shape returned by fullRecords /
// previewData GraphQL mutations) into row-as-object — what pivotUtils.ts
// and applyDrillStack consume. Pure, allocation-free per row beyond the
// outer map.
export function rowsToObjects(
  columns: Array<{ name: string }>,
  data: any[][],
): Array<Record<string, any>> {
  return data.map((row) => {
    const obj: Record<string, any> = {};
    for (let i = 0; i < columns.length; i++) {
      obj[columns[i].name] = row[i];
    }
    return obj;
  });
}

// RFC-4180-ish CSV cell escaping: wrap in quotes if the cell contains a
// comma, quote, newline, or carriage return; double-up internal quotes.
function csvCell(value: unknown): string {
  if (value === null || value === undefined) return '';
  const s = String(value);
  if (/[",\n\r]/.test(s)) {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return s;
}

// Serialize the post-drill-filter + post-aggregation rows (what S2 is
// actually rendering) to a CSV string. Columns are ordered as:
//   [pivotConfig.rows..., pivotConfig.cols..., pivotConfig.values...]
// One row per distinct (rows..., cols...) tuple. This is the same data
// the user sees in the pivot sheet's cells (sans subtotal/grand-total
// rows — those are S2-side renderings, not part of the agg result).
export function buildPivotCsv(
  aggregatedRows: Array<Record<string, any>>,
  pivotConfig: {
    rows: string[];
    cols: string[];
    values: Array<{ field: string; aggregation: string }>;
  },
): string {
  const headerFields = [
    ...pivotConfig.rows,
    ...pivotConfig.cols,
    ...pivotConfig.values.map((v) => `${v.aggregation}(${v.field})`),
  ];
  const valueFields = [
    ...pivotConfig.rows,
    ...pivotConfig.cols,
    ...pivotConfig.values.map((v) => v.field),
  ];
  const lines = [headerFields.map(csvCell).join(',')];
  for (const row of aggregatedRows) {
    lines.push(valueFields.map((f) => csvCell(row[f])).join(','));
  }
  return lines.join('\n');
}

// ── Date-part decomposition ─────────────────────────────────────────────
// Detects date/datetime columns and synthesizes Year / Quarter / Month
// derived columns so the user can build a date hierarchy in the pivot
// (Rows = [OrderDate (Year), OrderDate (Quarter), OrderDate (Month)] →
// drill year → quarter → month). Day-level + week/weekday splits are a
// deliberate follow-up (daily granularity explodes row counts).

// Month labels are number-prefixed so they sort lexically in the right
// order ("01 Jan" < "02 Feb" < … < "12 Dec") while staying readable —
// plain "Jan"/"Feb" would sort alphabetically (Apr, Aug, Dec…).
const MONTH_LABELS = [
  '01 Jan', '02 Feb', '03 Mar', '04 Apr', '05 May', '06 Jun',
  '07 Jul', '08 Aug', '09 Sep', '10 Oct', '11 Nov', '12 Dec',
];

export const DATE_PART_SUFFIXES = [' (Year)', ' (Quarter)', ' (Month)'] as const;

interface DateParts {
  year: string;
  quarter: string;
  month: string;
}

// Extract year/quarter/month from a cell value. Handles ISO-ish strings
// (YYYY-MM-DD…) by substring (avoids timezone shifting), and falls back
// to Date parsing (UTC) for Date objects / epoch numbers.
function parseDateParts(v: unknown): DateParts | null {
  if (v === null || v === undefined || v === '') return null;
  let year: number;
  let month: number; // 1-12

  if (typeof v === 'string') {
    const m = v.match(/^(\d{4})-(\d{2})/);
    if (m) {
      year = Number(m[1]);
      month = Number(m[2]);
    } else {
      const d = new Date(v);
      if (Number.isNaN(d.getTime())) return null;
      year = d.getUTCFullYear();
      month = d.getUTCMonth() + 1;
    }
  } else if (v instanceof Date) {
    if (Number.isNaN(v.getTime())) return null;
    year = v.getUTCFullYear();
    month = v.getUTCMonth() + 1;
  } else if (typeof v === 'number') {
    const d = new Date(v);
    if (Number.isNaN(d.getTime())) return null;
    year = d.getUTCFullYear();
    month = d.getUTCMonth() + 1;
  } else {
    return null;
  }

  if (!month || month < 1 || month > 12) return null;
  return {
    year: String(year),
    quarter: `Q${Math.ceil(month / 3)}`,
    month: MONTH_LABELS[month - 1],
  };
}

// Augment a row-object dataset with Year/Quarter/Month columns for every
// detected date/datetime column. Returns the augmented columns + rows and
// the list of synthetic field names. No-op (returns inputs) when no date
// columns are detected or date formatting is globally disabled.
export function deriveDateParts(
  columns: Array<{ name: string; type?: string }>,
  rows: Array<Record<string, any>>,
): {
  columns: Array<{ name: string; type?: string }>;
  rows: Array<Record<string, any>>;
  derivedFields: string[];
} {
  // collectDateColumns samples values to catch string-typed dates too;
  // a 50-row sample is plenty for type detection.
  const dateCols = collectDateColumns(columns, rows.slice(0, 50));
  if (dateCols.size === 0) {
    return { columns, rows, derivedFields: [] };
  }

  const specs = Array.from(dateCols.keys()).map((src) => ({
    src,
    year: `${src} (Year)`,
    quarter: `${src} (Quarter)`,
    month: `${src} (Month)`,
  }));

  const newColumns = [...columns];
  const derivedFields: string[] = [];
  for (const s of specs) {
    // All three are categorical row dimensions (values are string labels
    // like "2024" / "Q1" / "03 Mar"), so type them VARCHAR — keeps them
    // out of the numeric-only Values (measures) picker.
    newColumns.push(
      { name: s.year, type: 'VARCHAR' },
      { name: s.quarter, type: 'VARCHAR' },
      { name: s.month, type: 'VARCHAR' },
    );
    derivedFields.push(s.year, s.quarter, s.month);
  }

  const newRows = rows.map((row) => {
    const out: Record<string, any> = { ...row };
    for (const s of specs) {
      const parts = parseDateParts(row[s.src]);
      out[s.year] = parts ? parts.year : null;
      out[s.quarter] = parts ? parts.quarter : null;
      out[s.month] = parts ? parts.month : null;
    }
    return out;
  });

  return { columns: newColumns, rows: newRows, derivedFields };
}

// Trigger a CSV download in the browser. Only safe to call in client
// code (uses URL.createObjectURL).
export function downloadCsv(filename: string, csv: string): void {
  if (typeof window === 'undefined') return;
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename.endsWith('.csv') ? filename : `${filename}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
