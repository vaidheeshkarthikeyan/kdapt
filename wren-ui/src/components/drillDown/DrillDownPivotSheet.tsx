// Thin S2 PivotSheet wrapper for the Drill Down view.
//
// Intentionally a sibling of (not a refactor of) report/ReportSection/
// S2DataTable.tsx. Extracting the shared S2 boilerplate from that 1.6kloc
// file was scoped out per the plan (the diff would be too large to keep
// safe). The pieces below mirror the same S2 setup primitives:
// SheetComponent, aggregateForPivotSheet, dataCfg.fields shape, totals
// config — but skip the filter popover UI, sort menu, flat-mode toggle,
// AI controls, and theming complexity that S2DataTable owns. Those can
// be folded in later by extracting a shared S2PivotSheet component.

import { useMemo, useRef } from 'react';
import dynamic from 'next/dynamic';
import type {
  S2DataConfig,
  TargetCellInfo,
  Total,
} from '@antv/s2';
import type { SheetComponentOptions } from '@antv/s2-react';
import {
  aggregateForPivotSheet,
} from '@/components/report/pivotUtils';
import {
  buildCellFormatter,
  profileColumns,
} from '@/components/report/dataTableFormatters';
import { collectAmountColumns } from '@/utils/amountFormat';
import { collectDateColumns } from '@/utils/dateFormat';
import type {
  DrillDownPivotConfig,
  DrillStackEntry,
} from './drillDownUtils';
import {
  DATE_PART_SUFFIXES,
  inferDrillTargetFromS2Cell,
} from './drillDownUtils';

// S2's `aggregation` enum strings differ from our internal lowercase
// names. Keep this map in sync with the one in S2DataTable.tsx; the
// upstream API hasn't changed in 2.x so divergence risk is low.
type S2Agg = 'SUM' | 'MIN' | 'MAX' | 'AVG' | 'COUNT';
const S2_AGG: Record<string, S2Agg> = {
  sum: 'SUM',
  avg: 'AVG',
  min: 'MIN',
  max: 'MAX',
  count: 'COUNT',
  // S2 has no native distinct count; surface as plain COUNT and rely on
  // pre-aggregation (aggregateForPivotSheet) for the actual countDistinct
  // math in row cells. Subtotal/grand-total cells will fall back to
  // COUNT, which is a small fidelity gap that won't matter for v1.
  countDistinct: 'COUNT',
};

// Match the lazy import S2DataTable uses — SheetComponent is a chunky
// canvas component that has no value during SSR.
const SheetComponent = dynamic(
  () => import('@antv/s2-react').then((m) => m.SheetComponent),
  { ssr: false, loading: () => <div style={{ height: 120 }} /> },
);

// S2's English locale is opt-in; default ships zh_CN labels for the
// built-in "Total" rows, sort menu, etc. We init once on first mount
// so the locale switch is a side effect that survives across instances.
let s2LocaleInitialized = false;
const ensureEnglishLocale = () => {
  if (s2LocaleInitialized || typeof window === 'undefined') return;
  s2LocaleInitialized = true;
  import('@antv/s2').then((m) => {
    try {
      m.setLang('en_US');
    } catch {
      /* setLang missing in older builds — locale stays as default */
    }
  });
};

function buildTotals(pivot: DrillDownPivotConfig): {
  row?: Total;
  col?: Total;
} {
  const t = pivot.totals ?? {};
  const primaryAggKey = pivot.values[0]?.aggregation;
  const primaryAgg = primaryAggKey ? S2_AGG[primaryAggKey] : undefined;
  return {
    row: {
      showGrandTotals: !!t.rowGrandTotals,
      showSubTotals: !!t.rowSubTotals,
      subTotalsDimensions: t.rowSubTotals
        ? pivot.rows.slice(0, -1)
        : undefined,
      calcGrandTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
      calcSubTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
    },
    col: {
      showGrandTotals: !!t.colGrandTotals,
      showSubTotals: !!t.colSubTotals,
      subTotalsDimensions: t.colSubTotals
        ? pivot.cols.slice(0, -1)
        : undefined,
      calcGrandTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
      calcSubTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
    },
  };
}

export interface DrillDownPivotSheetProps {
  // Already drill-stack-filtered rows as objects. The parent (DrillDownView)
  // is responsible for calling applyDrillStack(rowsAsObjects, drillStack)
  // before passing in — keeps this component free of stack semantics.
  rows: Array<Record<string, any>>;
  columns: Array<{ name: string; type?: string }>;
  pivotConfig: DrillDownPivotConfig;
  // Fired when the user clicks a row cell that maps to a drillable
  // dimension. The parent pushes the entry onto its drill stack.
  onDrillInto?: (entry: DrillStackEntry) => void;
  // 'tree' renders row dimensions as a collapsible hierarchy (expand
  // year → quarter → month inline); 'grid' is the flat default.
  hierarchyType?: 'grid' | 'tree';
  height?: number;
  // Optional formatter applied to drill labels (e.g. amount/currency or
  // date formatting). Receives the dimension name + raw cell value.
  formatDrillLabel?: (dim: string, value: any) => string;
}

export function DrillDownPivotSheet({
  rows,
  columns,
  pivotConfig,
  onDrillInto,
  hierarchyType = 'grid',
  height = 480,
  formatDrillLabel,
}: DrillDownPivotSheetProps) {
  ensureEnglishLocale();

  // Cache the live pivotConfig in a ref so the onRowCellClick closure can
  // read it without forcing the SheetComponent to re-instantiate (S2 is
  // expensive to remount — canvas teardown + re-layout).
  const pivotRef = useRef(pivotConfig);
  pivotRef.current = pivotConfig;

  const onDrillIntoRef = useRef(onDrillInto);
  onDrillIntoRef.current = onDrillInto;

  const formatLabelRef = useRef(formatDrillLabel);
  formatLabelRef.current = formatDrillLabel;

  const dataCfg: S2DataConfig | null = useMemo(() => {
    if (
      !pivotConfig ||
      !pivotConfig.rows?.length ||
      !pivotConfig.values?.length
    ) {
      return null;
    }
    // CRITICAL: PivotSheet does not auto-aggregate duplicates — we have
    // to roll up (rows..., cols...) keys ourselves so two flat rows with
    // the same row dimension don't silently collapse to the last value.
    // See pivotUtils.aggregateForPivotSheet docstring.
    const aggregated = aggregateForPivotSheet(rows, pivotConfig);

    // Cell formatting parity with the Answer-tab pivot (S2DataTable): apply
    // the same amount/currency + date formatters, which honor the
    // NEXT_PUBLIC_AMOUNT_FORMAT_*, currency-symbol, and date-format env
    // flags. Measure cells (e.g. summed AMOUNTCUR) render as currency;
    // date columns render with the configured date format. Derived
    // Year/Quarter/Month columns already carry display-ready labels, so
    // they're passed through unformatted.
    const amountCols = collectAmountColumns(columns);
    const dateCols = collectDateColumns(columns, rows.slice(0, 50));
    // Smart decimals over the aggregated values actually shown.
    const profiles = profileColumns(
      aggregated,
      columns.map((c) => c.name),
    );
    const meta = columns.map((col) => {
      const isDerived = DATE_PART_SUFFIXES.some((s) => col.name.endsWith(s));
      if (isDerived) {
        return { field: col.name, name: col.name };
      }
      const colWithSemantics =
        amountCols.has(col.name) && !(col as any).semanticType
          ? { ...col, semanticType: 'currency' }
          : col;
      const dateKind = dateCols.get(col.name);
      const fmt = buildCellFormatter(
        colWithSemantics as any,
        dateKind ? ({ format: dateKind } as any) : undefined,
        profiles.get(col.name),
      );
      return {
        field: col.name,
        name: col.name,
        formatter: (v: unknown) => fmt(v),
      };
    });

    return {
      data: aggregated,
      fields: {
        rows: pivotConfig.rows,
        columns: pivotConfig.cols,
        values: pivotConfig.values.map((v) => v.field),
        valueInCols: true,
      },
      meta,
    };
  }, [rows, pivotConfig, columns]);

  const options: SheetComponentOptions = useMemo(
    () => ({
      width: undefined,
      height,
      showSeriesNumber: false,
      // See the same flag in S2DataTable.tsx — s2-react flips this to
      // true by default and S2 then replaces our action icons with the
      // built-in sort triangle. We're not registering custom icons here,
      // but keeping it false matches the behavior of the report tab so
      // the look is consistent.
      showDefaultHeaderActionIcon: false,
      csp: { iconStrategy: 'path' as const },
      interaction: {
        enableCopy: true,
        selectedCellsSpotlight: true,
        // Allow column + row resizing so the user can read long labels.
        resize: { colCellVertical: true, rowCellHorizontal: true },
      },
      tooltip: {
        enable: true,
        operation: {
          // S2's pivot sort-by-measure menu is useful and has no
          // client-side equivalent here, so leave it enabled.
          sort: true,
          tableSort: true,
          menu: { items: [] },
        },
      },
      totals: buildTotals(pivotConfig),
      frozenRowHeader: true,
      // Tree mode renders the row dimensions as a collapsible hierarchy.
      // expandDepth: 0 starts collapsed to the outermost dimension (e.g.
      // Year), so the user sees the summary and expands into quarter/month.
      hierarchyType,
      ...(hierarchyType === 'tree'
        ? { style: { rowCell: { expandDepth: 0 } } }
        : {}),
    }),
    [pivotConfig, height, hierarchyType],
  );

  // Map an S2 row-cell click to a DrillStackEntry. Row cells in pivot
  // mode have viewMeta.rowQuery — an object keyed by row-dimension name.
  // The deepest dimension present is the cell's own dimension (see
  // inferDrillTargetFromS2Cell for the resolution rules).
  const handleRowCellClick = (info: TargetCellInfo) => {
    if (!onDrillIntoRef.current) return;
    const rowQuery = (info?.viewMeta as any)?.rowQuery as
      | Record<string, any>
      | undefined;
    const entry = inferDrillTargetFromS2Cell(rowQuery, pivotRef.current, {
      formatLabel: formatLabelRef.current,
    });
    if (entry) onDrillIntoRef.current(entry);
  };

  if (!dataCfg) {
    return (
      <div
        style={{
          padding: 24,
          textAlign: 'center',
          color: 'rgba(0,0,0,0.45)',
        }}
      >
        Drill Down needs at least one row dimension and one measure.
      </div>
    );
  }

  return (
    <div style={{ position: 'relative', width: '100%' }}>
      <SheetComponent
        sheetType="pivot"
        dataCfg={dataCfg}
        options={options}
        adaptive={{ width: true, height: false }}
        onRowCellClick={handleRowCellClick}
      />
    </div>
  );
}

export default DrillDownPivotSheet;
