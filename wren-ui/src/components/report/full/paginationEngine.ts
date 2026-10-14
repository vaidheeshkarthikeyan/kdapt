// Pure pagination engine for the Full Report's multi-page records table.
// No React, no DOM — same function feeds both the HTML preview
// (PaginatedRecordsTable.tsx) and the PDF renderer
// (PdfPaginatedRecordsTable.tsx) so the page breaks line up.

import type { ColumnMeta, GroupByConfig, RenderPage, RenderRow } from './types';

const DEFAULT_ROWS_PER_PAGE = 40;

// Stable comparator across mixed types. Numbers compare numerically, strings
// case-insensitively, null/undefined sort last so empty groups land at the
// end instead of mixing with real values.
function compareCell(a: any, b: any): number {
  const aNil = a === null || a === undefined;
  const bNil = b === null || b === undefined;
  if (aNil && bNil) return 0;
  if (aNil) return 1;
  if (bNil) return -1;
  if (typeof a === 'number' && typeof b === 'number') return a - b;
  return String(a).toLowerCase().localeCompare(String(b).toLowerCase());
}

function colIndexMap(columns: ColumnMeta[]): Record<string, number> {
  const m: Record<string, number> = {};
  columns.forEach((c, i) => (m[c.name] = i));
  return m;
}

function toFiniteNumber(v: any): number | null {
  if (v === null || v === undefined || v === '') return null;
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? n : null;
}

function sortRowsByGroup(rows: any[][], groupCols: number[]): any[][] {
  if (groupCols.length === 0) return rows.slice();
  return rows.slice().sort((ra, rb) => {
    for (const ci of groupCols) {
      const c = compareCell(ra[ci], rb[ci]);
      if (c !== 0) return c;
    }
    return 0;
  });
}

// Build the linear list of RenderRows BEFORE pagination: walk the sorted
// rows, emit a subtotal row each time any group-by column at level L
// changes, and a grand_total row at the very end. Subtotals at deeper
// levels emit before subtotals at shallower levels (innermost first).
function buildLinearRows(
  rows: any[][],
  columns: ColumnMeta[],
  config: GroupByConfig,
): RenderRow[] {
  const groupIdx = config.groupBy
    .map((g) => colIndexMap(columns)[g])
    .filter((i): i is number => typeof i === 'number' && i >= 0);
  const subtotalIdx = config.subtotalColumns
    .map((s) => colIndexMap(columns)[s])
    .filter((i): i is number => typeof i === 'number' && i >= 0);

  const sorted = sortRowsByGroup(rows, groupIdx);
  const out: RenderRow[] = [];

  // Running subtotals per level, plus grand totals.
  const levelSums: Record<number, Record<number, number>> = {};
  const grandSums: Record<number, number> = {};
  const lastValues: Record<number, any> = {};

  const initLevel = (lvl: number) => {
    levelSums[lvl] = {};
    subtotalIdx.forEach((ci) => (levelSums[lvl][ci] = 0));
  };

  groupIdx.forEach((_, lvl) => initLevel(lvl));
  subtotalIdx.forEach((ci) => (grandSums[ci] = 0));

  const emitSubtotal = (lvl: number, groupValue: any) => {
    const values: (string | number | null)[] = columns.map(() => null);
    subtotalIdx.forEach((ci) => {
      values[ci] = levelSums[lvl][ci] ?? 0;
    });
    out.push({
      kind: 'subtotal',
      values,
      breakLevel: lvl,
      label: `Subtotal — ${groupValue ?? '(blank)'}`,
    });
  };

  for (let r = 0; r < sorted.length; r++) {
    const row = sorted[r];

    // On level break, flush all DEEPER levels first (innermost subtotals).
    if (r > 0 && groupIdx.length > 0) {
      let breakAt: number | null = null;
      for (let lvl = 0; lvl < groupIdx.length; lvl++) {
        if (compareCell(lastValues[lvl], row[groupIdx[lvl]]) !== 0) {
          breakAt = lvl;
          break;
        }
      }
      if (breakAt !== null) {
        // Flush subtotals from deepest → breakAt (inclusive).
        for (let lvl = groupIdx.length - 1; lvl >= breakAt; lvl--) {
          emitSubtotal(lvl, lastValues[lvl]);
          initLevel(lvl);
        }
      }
    }

    // Emit the data row.
    out.push({ kind: 'data', values: row.slice() });

    // Accumulate per-level + grand sums.
    subtotalIdx.forEach((ci) => {
      const n = toFiniteNumber(row[ci]) ?? 0;
      groupIdx.forEach((_g, lvl) => (levelSums[lvl][ci] += n));
      grandSums[ci] += n;
    });

    // Track last seen values per level.
    groupIdx.forEach((gi, lvl) => (lastValues[lvl] = row[gi]));
  }

  // Final flush — emit subtotals for every level still pending.
  if (sorted.length > 0 && groupIdx.length > 0) {
    for (let lvl = groupIdx.length - 1; lvl >= 0; lvl--) {
      emitSubtotal(lvl, lastValues[lvl]);
    }
  }

  // Grand total (only when subtotal columns are configured).
  if (subtotalIdx.length > 0 && sorted.length > 0) {
    const values: (string | number | null)[] = columns.map(() => null);
    subtotalIdx.forEach((ci) => (values[ci] = grandSums[ci]));
    out.push({ kind: 'grand_total', values, label: 'Grand Total' });
  }

  return out;
}

export interface PaginateOptions {
  rowsPerPage?: number;
}

/** Build paginated render output for the Full Report records table. */
export function paginate(
  rows: any[][],
  columns: ColumnMeta[],
  config: GroupByConfig,
  options: PaginateOptions = {},
): RenderPage[] {
  const rowsPerPage = options.rowsPerPage ?? DEFAULT_ROWS_PER_PAGE;
  if (rowsPerPage <= 0) {
    throw new Error('rowsPerPage must be positive');
  }

  const linear = buildLinearRows(rows, columns, config);
  if (linear.length === 0) {
    return [{ pageNumber: 1, totalPages: 1, rows: [] }];
  }

  const pages: RenderRow[][] = [];
  let current: RenderRow[] = [];

  for (const r of linear) {
    if (current.length >= rowsPerPage) {
      pages.push(current);
      current = [];
    }
    current.push(r);
  }
  if (current.length > 0) pages.push(current);

  return pages.map((rs, i) => ({
    pageNumber: i + 1,
    totalPages: pages.length,
    rows: rs,
  }));
}
