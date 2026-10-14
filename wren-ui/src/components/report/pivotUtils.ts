import {
  DataTableAggregationFn,
  DataTablePivotConfig,
  DataTablePivotValue,
} from './types';

const SUBTOTAL_SENTINEL = '__subtotal__';
const GRAND_TOTAL_SENTINEL = '__grand__';

export function aggregate(
  values: Array<unknown>,
  fn: DataTableAggregationFn,
): number | null {
  const nums = values
    .map((v) => (typeof v === 'number' ? v : Number(v)))
    .filter((v) => isFinite(v));
  if (fn === 'count')
    return values.filter((v) => v !== null && v !== undefined).length;
  if (fn === 'countDistinct') {
    const set = new Set(values.filter((v) => v !== null && v !== undefined));
    return set.size;
  }
  if (nums.length === 0) return null;
  switch (fn) {
    case 'sum':
      return nums.reduce((a, b) => a + b, 0);
    case 'avg':
      return nums.reduce((a, b) => a + b, 0) / nums.length;
    case 'min':
      return Math.min(...nums);
    case 'max':
      return Math.max(...nums);
    default:
      return null;
  }
}

function keyOf(row: Record<string, unknown>, fields: string[]): string {
  return fields.map((f) => String(row[f] ?? '')).join('');
}

function displayOf(
  row: Record<string, unknown>,
  fields: string[],
): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of fields) out[f] = row[f];
  return out;
}

export interface FlatPivotRow {
  /** Row-dimension values in order (some may be subtotal/grand-total placeholders) */
  rowKeys: Record<string, unknown>;
  /** Column-dimension values for the measure — flat string key built from cols + value-field */
  cells: Record<string, number | null>;
  /** Marker for row type, useful for styling */
  kind: 'data' | 'subtotal' | 'grand';
  /** Subtotal dimension depth (0 = top-level subtotal) */
  subtotalLevel?: number;
}

export interface PivotResult {
  rowKeys: Array<Record<string, unknown>>;
  /** Ordered list of flattened column-cell keys (what cells each row has) */
  cellColumns: Array<{
    key: string;
    colValues: Record<string, unknown>;
    valueField: DataTablePivotValue;
  }>;
  rows: FlatPivotRow[];
}

/**
 * Pure pivot engine. Groups `data` by `pivot.rows` and `pivot.cols`, computes
 * aggregated cells per measure, and optionally emits subtotal + grand-total
 * rows. The result is a rectangular row×cell structure that both the S2
 * renderer (as its pre-computed `dataCfg`) and the PDF renderer can consume
 * without any extra aggregation logic.
 */
export function computePivot(
  data: Array<Record<string, unknown>>,
  pivot: DataTablePivotConfig,
): PivotResult {
  const { rows, cols, values, totals } = pivot;

  // Collect distinct column keys (in insertion order)
  const colKeySet = new Map<string, Record<string, unknown>>();
  for (const r of data) {
    const key = keyOf(r, cols);
    if (!colKeySet.has(key)) colKeySet.set(key, displayOf(r, cols));
  }

  const cellColumns = Array.from(colKeySet.entries()).flatMap(
    ([colKey, colValues]) =>
      values.map((v) => ({
        key: `${colKey}${v.field}${v.aggregation}`,
        colValues,
        valueField: v,
      })),
  );

  // Build nested row tree
  type Node = {
    level: number;
    displayRow: Record<string, unknown>;
    rowsData: Array<Record<string, unknown>>;
    children: Map<string, Node>;
  };
  const root: Node = {
    level: -1,
    displayRow: {},
    rowsData: [...data],
    children: new Map(),
  };

  for (const r of data) {
    let node = root;
    for (let i = 0; i < rows.length; i++) {
      const field = rows[i];
      const v = r[field];
      const k = String(v ?? '');
      let child = node.children.get(k);
      if (!child) {
        child = {
          level: i,
          displayRow: { ...node.displayRow, [field]: v },
          rowsData: [],
          children: new Map(),
        };
        node.children.set(k, child);
      }
      child.rowsData.push(r);
      node = child;
    }
  }

  const cellsForRows = (
    subset: Array<Record<string, unknown>>,
  ): Record<string, number | null> => {
    const out: Record<string, number | null> = {};
    for (const cc of cellColumns) {
      const matching = subset.filter(
        (r) => keyOf(r, cols) === keyOf(cc.colValues, cols),
      );
      const raw = matching.map((r) => r[cc.valueField.field]);
      out[cc.key] = aggregate(raw, cc.valueField.aggregation);
    }
    return out;
  };

  const out: FlatPivotRow[] = [];

  const walk = (node: Node) => {
    if (node.children.size === 0) {
      out.push({
        rowKeys: node.displayRow,
        cells: cellsForRows(node.rowsData),
        kind: 'data',
      });
      return;
    }
    for (const child of node.children.values()) {
      walk(child);
    }
    // Emit subtotal for any non-root node with > 1 child if enabled
    if (totals?.rowSubTotals && node.level >= 0 && rows.length > 1) {
      const subtotalRow: Record<string, unknown> = { ...node.displayRow };
      for (let i = node.level + 1; i < rows.length; i++) {
        subtotalRow[rows[i]] = SUBTOTAL_SENTINEL;
      }
      out.push({
        rowKeys: subtotalRow,
        cells: cellsForRows(node.rowsData),
        kind: 'subtotal',
        subtotalLevel: node.level,
      });
    }
  };

  for (const child of root.children.values()) walk(child);

  if (totals?.rowGrandTotals) {
    const grand: Record<string, unknown> = {};
    for (const f of rows) grand[f] = GRAND_TOTAL_SENTINEL;
    out.push({
      rowKeys: grand,
      cells: cellsForRows(data),
      kind: 'grand',
    });
  }

  return {
    rowKeys: out.map((r) => r.rowKeys),
    cellColumns,
    rows: out,
  };
}

export function isSubtotalMarker(v: unknown): boolean {
  return v === SUBTOTAL_SENTINEL;
}

export function isGrandTotalMarker(v: unknown): boolean {
  return v === GRAND_TOTAL_SENTINEL;
}

export function renderRowDimValue(v: unknown): string {
  if (isGrandTotalMarker(v)) return 'Grand total';
  if (isSubtotalMarker(v)) return '';
  return v === null || v === undefined ? '' : String(v);
}

/**
 * Pre-aggregates raw rows into a flat array suitable for S2 PivotSheet's
 * `dataCfg.data`. S2's PivotSheet does NOT auto-aggregate duplicates — it
 * expects exactly one row per (rows..., cols...) tuple. Without this step,
 * two flat rows that share the same row key would silently collapse to the
 * last one, producing wrong totals (e.g. two "Miami Hotel" rows with
 * different revenues showing only the second value).
 *
 * The result has one row per distinct (row-dim, col-dim) combination, with
 * each value field aggregated according to its declared aggregation.
 */
export function aggregateForPivotSheet(
  rows: Array<Record<string, any>>,
  pivot: DataTablePivotConfig,
): Array<Record<string, any>> {
  if (!pivot.values.length) return rows;
  const dimFields = [...pivot.rows, ...pivot.cols];
  if (!dimFields.length) return rows;

  const groups = new Map<
    string,
    { keys: Record<string, unknown>; rows: Array<Record<string, any>> }
  >();

  for (const row of rows) {
    const key = dimFields.map((f) => String(row[f] ?? '')).join('||');
    let bucket = groups.get(key);
    if (!bucket) {
      const keys: Record<string, unknown> = {};
      for (const f of dimFields) keys[f] = row[f];
      bucket = { keys, rows: [] };
      groups.set(key, bucket);
    }
    bucket.rows.push(row);
  }

  const result: Array<Record<string, any>> = [];
  for (const { keys, rows: groupRows } of groups.values()) {
    const aggRow: Record<string, any> = { ...keys };
    for (const valueDef of pivot.values) {
      aggRow[valueDef.field] = aggregate(
        groupRows.map((r) => r[valueDef.field]),
        valueDef.aggregation,
      );
    }
    result.push(aggRow);
  }
  return result;
}
