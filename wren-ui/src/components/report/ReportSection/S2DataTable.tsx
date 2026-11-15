import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import {
  Button,
  ConfigProvider,
  Empty,
  Input,
  InputNumber,
  Popover,
  Segmented,
  Select,
  Skeleton,
  Space,
  Switch,
  Tag,
  Tooltip,
  Typography,
  message,
} from 'antd';
import ApartmentOutlined from '@ant-design/icons/ApartmentOutlined';
import FunctionOutlined from '@ant-design/icons/FunctionOutlined';
import RobotOutlined from '@ant-design/icons/RobotOutlined';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import SortAscendingOutlined from '@ant-design/icons/SortAscendingOutlined';
import SortDescendingOutlined from '@ant-design/icons/SortDescendingOutlined';
import TableOutlined from '@ant-design/icons/TableOutlined';
import {
  useGeneratePivotSuggestionMutation,
  usePivotSuggestionResultLazyQuery,
} from '@/apollo/client/graphql/home.generated';
import type {
  CustomSVGIcon,
  HeaderActionIcon,
  Node as S2Node,
  S2DataConfig,
  SortParams,
  SpreadSheet,
  TargetCellInfo,
  ThemeCfg,
  Meta,
  Total,
} from '@antv/s2';
import type { SheetComponentOptions } from '@antv/s2-react';
import { useAppTheme } from '@/contexts/AppTheme';
import {
  DataTableAggregationFn,
  DataTablePivotConfig,
  DataTableSectionConfig,
  ReportData,
} from '../types';
import {
  buildCellFormatter,
  isNumericType,
  NumericProfile,
  profileColumns,
} from '../dataTableFormatters';
import { collectAmountColumns } from '@/utils/amountFormat';
import { collectDateColumns } from '@/utils/dateFormat';
import { aggregateForPivotSheet } from '../pivotUtils';
import type { PivotOverride } from '@/components/pages/home/promptThread/AnswerResult';

// ── Per-column filter / sort state shapes ──────────────────────────────────
type ColumnFilter =
  | { kind: 'text'; contains: string }
  | { kind: 'number'; min: number | null; max: number | null };

type SortState = { field: string; order: 'asc' | 'desc' } | null;

// Inline SVG funnel icons registered with S2 via customSVGIcons. S2 accepts a
// raw <svg> string in CustomSVGIcon.src. Two variants so an active filter is
// visually obvious (the displayCondition swaps which one renders).
const S2_ICON_FILTER = 's2dtFilter';
const S2_ICON_FILTER_ACTIVE = 's2dtFilterOn';
// S2's GuiIcon strips any inline `fill` and re-applies the theme fill, so we
// don't set one here. viewBox must be "0 0 1024 1024" — S2 hardcodes this
// for its path-mode parser (see node_modules/@antv/s2/.../gui-icon.js).
// Source: Ant Design Icons FilterFilled (recognizable funnel shape with a
// distinct stem so it doesn't read as a plain triangle at small sizes).
const FUNNEL_OUTLINE =
  '<svg viewBox="0 0 1024 1024">' +
  '<path d="M349 838c0 17.7 14.2 32 31.8 32h262.4c17.6 0 31.8-14.3 31.8-32V642H349v196zM904 160H120c-17.7 0-32 14.3-32 32v66c0 16.7 6.5 32.5 18.3 44.3l443.2 443.2c1.4 1.4 3.7 1.4 5.1 0L998.7 302.3C1010.4 290.5 1017 274.7 1017 258v-66c0-17.7-14.3-32-32-32z"/>' +
  '</svg>';
const FUNNEL_SOLID = FUNNEL_OUTLINE;

// S2 CSS is vendored into src/styles/vendor/s2-react.css and imported from
// pages/_app.tsx — Next.js Pages Router won't load .css files directly from
// node_modules in this project's config.

const SheetComponent = dynamic(
  () => import('@antv/s2-react').then((m) => m.SheetComponent),
  { ssr: false, loading: () => <div style={{ height: 120 }} /> },
);

// AntV S2 ships with zh_CN as the default locale, so built-in labels
// (Total, sort menu, filter dialog, etc.) appear in Chinese unless we
// explicitly switch. Done as a side-effect dynamic import so the call
// only runs in the browser and stays out of the server bundle.
let s2LocaleInitialized = false;
const ensureEnglishLocale = () => {
  if (s2LocaleInitialized || typeof window === 'undefined') return;
  s2LocaleInitialized = true;
  import('@antv/s2').then((m) => {
    try {
      m.setLang('en_US');
    } catch {
      // setLang is a side-effect; if the call fails (e.g. older S2 build)
      // we simply leave the default locale in place.
    }
  });
};

interface Props {
  config: DataTableSectionConfig;
  reportData: ReportData;
  primaryColor?: string;
  /**
   * Thread-response id. When set AND no authored/runtime pivot exists, the
   * first transition to Pivot mode triggers an AI-suggested layout
   * (`generatePivotSuggestion` GraphQL mutation + `pivotSuggestionResult`
   * polling). Subsequent user edits via Configure pivot survive.
   */
  responseId?: number;
  /**
   * Optional callback fired whenever the viewer's mode (flat/pivot) or
   * effective pivot config changes. Used by the Answer tab to mirror the
   * data preview's pivot into the Report tab via AnswerResult's
   * pivotOverride state. Report-side instances pass nothing.
   */
  onPivotChange?: (override: PivotOverride) => void;
  /**
   * Optional node rendered right-aligned on the toolbar row (e.g. the CSV
   * export buttons from the data-preview path). The Report path doesn't
   * pass this, so its toolbar is unaffected.
   */
  toolbarExtra?: React.ReactNode;
}

type AggEnum = 'SUM' | 'MIN' | 'MAX' | 'AVG' | 'COUNT';

const S2_AGG: Record<string, AggEnum> = {
  sum: 'SUM',
  avg: 'AVG',
  min: 'MIN',
  max: 'MAX',
  count: 'COUNT',
  countDistinct: 'COUNT',
};

const TOTAL_ROW_MARKER = '__total_row__';

// Build the per-column header annotation map from live sort + filter state.
// Returned as { fieldName: "↑ asc  ·  contains \"west\"" } and rendered as
// the second line of the column header (see buildMeta + colCell.maxLines).
function buildHeaderAnnotations(
  sortState: SortState,
  columnFilters: Record<string, ColumnFilter>,
): Record<string, string> {
  const out: Record<string, string> = {};
  if (sortState) {
    out[sortState.field] = sortState.order === 'asc' ? '↑ asc' : '↓ desc';
  }
  for (const [field, f] of Object.entries(columnFilters)) {
    let label: string;
    if (f.kind === 'text') {
      const v =
        f.contains.length > 18 ? `${f.contains.slice(0, 17)}…` : f.contains;
      label = `contains "${v}"`;
    } else if (f.min != null && f.max != null) {
      label = `${f.min} … ${f.max}`;
    } else if (f.min != null) {
      label = `≥ ${f.min}`;
    } else if (f.max != null) {
      label = `≤ ${f.max}`;
    } else {
      continue;
    }
    out[field] = out[field] ? `${out[field]}  ·  ${label}` : label;
  }
  return out;
}

// Toolbar "Decimals" picker. 'auto' = smart decimals per column.
type DecimalsChoice = 'auto' | 0 | 1 | 2 | 4;
const DECIMALS_OPTIONS: Array<{ label: string; value: DecimalsChoice }> = [
  { label: 'Auto', value: 'auto' },
  { label: '0', value: 0 },
  { label: '1', value: 1 },
  { label: '2', value: 2 },
  { label: '4', value: 4 },
];

const NEGATIVE_FILL_LIGHT = '#cf1322';
const NEGATIVE_FILL_DARK = '#ff7875';

function buildMeta(
  columns: ReportData['columns'],
  overrides: DataTableSectionConfig['columnOverrides'],
  sampleRows?: Array<Record<string, unknown>>,
  annotations?: Record<string, string>,
  numberOpts?: {
    // Per-column profile of the rows being displayed (smart decimals).
    profiles?: Map<string, NumericProfile>;
    // Toolbar picker; null = auto. An author's decimalPlaces still wins.
    decimals?: number | null;
  },
): Meta[] {
  // Result-set-level money classification so derived columns that carry no
  // money word themselves (e.g. Month_Over_Month_Change next to Total_Sales)
  // still format as currency.
  const amountCols = collectAmountColumns(columns);
  // Date/datetime classification (type-driven, plus a name+value heuristic
  // for string-typed derived dates). Applied as a synthetic format override
  // unless the user explicitly picked a format for the column.
  const dateCols = collectDateColumns(columns, sampleRows);
  return columns
    .filter((c) => !overrides?.[c.name]?.hidden)
    .map((col) => {
      const ov = overrides?.[col.name];
      const colWithSemantics =
        amountCols.has(col.name) && !col.semanticType
          ? { ...col, semanticType: 'currency' }
          : col;
      const dateKind = dateCols.get(col.name);
      let effOv =
        dateKind && !(ov?.format && ov.format !== 'auto')
          ? { ...ov, format: dateKind }
          : ov;
      if (
        numberOpts?.decimals != null &&
        ov?.decimalPlaces == null &&
        !dateKind &&
        isNumericType(col.type)
      ) {
        effOv = { ...effOv, decimalPlaces: numberOpts.decimals };
      }
      const fmt = buildCellFormatter(
        colWithSemantics,
        effOv,
        numberOpts?.profiles?.get(col.name),
      );
      const label = ov?.label ?? col.name;
      // Append the live sort/filter annotation as a second line of the
      // header cell. S2 honors `\n` when colCell.maxLines >= 2 and
      // wordWrap is on (configured in the options memo below).
      const annotation = annotations?.[col.name];
      return {
        field: col.name,
        name: annotation ? `${label}\n${annotation}` : label,
        formatter: (v: unknown) => fmt(v),
      } as Meta;
    });
}

function buildTotals(pivot: DataTablePivotConfig | undefined): {
  row?: Total;
  col?: Total;
} {
  if (!pivot) return {};
  const t = pivot.totals ?? {};
  const primaryAgg =
    pivot.values[0]?.aggregation && S2_AGG[pivot.values[0].aggregation];
  return {
    row: {
      showGrandTotals: !!t.rowGrandTotals,
      showSubTotals: !!t.rowSubTotals,
      subTotalsDimensions: t.rowSubTotals ? pivot.rows.slice(0, -1) : undefined,
      calcGrandTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
      calcSubTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
    },
    col: {
      showGrandTotals: !!t.colGrandTotals,
      showSubTotals: !!t.colSubTotals,
      subTotalsDimensions: t.colSubTotals ? pivot.cols.slice(0, -1) : undefined,
      calcGrandTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
      calcSubTotals: primaryAgg ? { aggregation: primaryAgg } : undefined,
    },
  };
}

function applyGlobalFilter(
  rows: Array<Record<string, any>>,
  needle: string,
): Array<Record<string, any>> {
  if (!needle) return rows;
  const n = needle.toLowerCase();
  return rows.filter((r) =>
    Object.values(r).some((v) =>
      v === null || v === undefined
        ? false
        : String(v).toLowerCase().includes(n),
    ),
  );
}

function applyColumnFilters(
  rows: Array<Record<string, any>>,
  filters: Record<string, ColumnFilter>,
): Array<Record<string, any>> {
  const entries = Object.entries(filters);
  if (!entries.length) return rows;
  return rows.filter((r) =>
    entries.every(([field, f]) => {
      const v = r[field];
      if (f.kind === 'text') {
        if (!f.contains) return true;
        if (v === null || v === undefined) return false;
        return String(v).toLowerCase().includes(f.contains.toLowerCase());
      }
      // numeric range
      const n = Number(v);
      if (!Number.isFinite(n)) return false;
      if (f.min != null && n < f.min) return false;
      if (f.max != null && n > f.max) return false;
      return true;
    }),
  );
}

function computeTotalsRow(
  rows: Array<Record<string, any>>,
  columns: ReportData['columns'],
): Record<string, any> | null {
  const numericCols = columns.filter((c) => isNumericType(c.type));
  if (!numericCols.length) return null;
  const totalsRow: Record<string, any> = { [TOTAL_ROW_MARKER]: true };
  const firstCol = columns[0];
  for (const col of columns) {
    if (numericCols.includes(col)) {
      const sum = rows.reduce((acc, r) => acc + Number(r[col.name] || 0), 0);
      totalsRow[col.name] = sum;
    } else if (col === firstCol) {
      totalsRow[col.name] = 'TOTAL';
    } else {
      totalsRow[col.name] = '';
    }
  }
  return totalsRow;
}

export default function S2DataTable({
  config,
  reportData,
  primaryColor,
  responseId,
  onPivotChange,
  toolbarExtra,
}: Props) {
  const { columns, rowsAsObjects } = reportData;
  const { effectiveMode, preset } = useAppTheme();

  // ── Viewer state ────────────────────────────────────────────────────────
  const authoredMode = config.mode ?? 'flat';
  const [viewMode, setViewMode] = useState<'flat' | 'pivot'>(authoredMode);
  useEffect(() => {
    setViewMode(authoredMode);
  }, [authoredMode]);

  // Force S2's built-in labels into English on first mount.
  useEffect(() => {
    ensureEnglishLocale();
  }, []);

  const authoredPivot = config.pivot;
  const [runtimePivot, setRuntimePivot] = useState<
    DataTablePivotConfig | undefined
  >(undefined);
  // Authored pivot always wins; runtime is the fallback for viewers who
  // switch into pivot mode on a section that wasn't authored for it.
  const pivot = authoredPivot ?? runtimePivot;

  // Bubble the effective view state up so the Answer tab can mirror it
  // into the Report tab. We emit on every change to mode or runtime pivot;
  // Report-side instances of S2DataTable simply don't pass onPivotChange.
  useEffect(() => {
    if (!onPivotChange) return;
    onPivotChange({ mode: viewMode, pivot: pivot ?? null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewMode, pivot]);

  // ── AI pivot suggestion ────────────────────────────────────────────────
  // Fires once when the user enters Pivot mode and there's no authored or
  // runtime layout yet. Result is applied to runtimePivot only — manual
  // edits via the Configure pivot popover always win after that.
  type AiStatus = 'idle' | 'loading' | 'ready' | 'error';
  const [aiStatus, setAiStatus] = useState<AiStatus>('idle');
  const [aiSummary, setAiSummary] = useState<{
    description: string;
    reasoning: string;
  } | null>(null);
  const aiQueryIdRef = useRef<string | null>(null);
  const aiPollIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [triggerPivotSuggestion] = useGeneratePivotSuggestionMutation();
  const [fetchPivotSuggestionResult] = usePivotSuggestionResultLazyQuery({
    fetchPolicy: 'no-cache',
  });

  const stopAiPolling = () => {
    if (aiPollIntervalRef.current) {
      clearInterval(aiPollIntervalRef.current);
      aiPollIntervalRef.current = null;
    }
  };
  // Cancel any in-flight poll on unmount.
  useEffect(() => stopAiPolling, []);

  useEffect(() => {
    if (
      viewMode !== 'pivot' ||
      authoredPivot ||
      runtimePivot ||
      !responseId ||
      aiStatus !== 'idle'
    ) {
      return;
    }
    let cancelled = false;
    setAiStatus('loading');
    (async () => {
      try {
        const res = await triggerPivotSuggestion({
          variables: { responseId },
        });
        const queryId = res.data?.generatePivotSuggestion?.queryId;
        if (!queryId) {
          if (!cancelled) setAiStatus('error');
          return;
        }
        aiQueryIdRef.current = queryId;
        // Poll every 1s for up to ~30s.
        let polls = 0;
        aiPollIntervalRef.current = setInterval(async () => {
          polls += 1;
          try {
            const r = await fetchPivotSuggestionResult({
              variables: { queryId },
            });
            const payload = r.data?.pivotSuggestionResult;
            if (!payload) return;
            if (payload.status === 'FINISHED' && payload.response) {
              stopAiPolling();
              if (cancelled) return;
              const p = payload.response;
              setRuntimePivot({
                rows: p.rows,
                cols: p.cols,
                values: p.values.map((v) => ({
                  field: v.field,
                  aggregation:
                    v.aggregation as DataTablePivotConfig['values'][number]['aggregation'],
                })),
                totals: {
                  rowGrandTotals: p.totals.rowGrandTotals,
                  rowSubTotals: p.totals.rowSubTotals,
                  colGrandTotals: p.totals.colGrandTotals,
                  colSubTotals: p.totals.colSubTotals,
                },
              });
              setAiSummary({
                description: p.description,
                reasoning: p.reasoning,
              });
              setAiStatus('ready');
            } else if (
              payload.status === 'FAILED' ||
              payload.status === 'STOPPED'
            ) {
              stopAiPolling();
              if (cancelled) return;
              setAiStatus('error');
              message.warning(
                payload.error?.message ||
                  'AI could not suggest a pivot layout — configure manually.',
              );
            } else if (polls > 30) {
              stopAiPolling();
              if (cancelled) return;
              setAiStatus('error');
              message.warning('AI pivot suggestion timed out.');
            }
          } catch (err) {
            // Transient poll failures are non-fatal.
            // eslint-disable-next-line no-console
            console.warn('[S2DataTable] pivot suggestion poll failed:', err);
          }
        }, 1000);
      } catch (err) {
        // eslint-disable-next-line no-console
        console.error('[S2DataTable] generatePivotSuggestion failed:', err);
        if (!cancelled) setAiStatus('error');
      }
    })();
    return () => {
      cancelled = true;
      stopAiPolling();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewMode, authoredPivot, runtimePivot, responseId]);

  const [globalFilter, setGlobalFilter] = useState('');
  const [columnFilters, setColumnFilters] = useState<
    Record<string, ColumnFilter>
  >({});
  const [sortState, setSortState] = useState<SortState>(null);
  const [showTotals, setShowTotals] = useState(false);

  // Header-anchored filter popover: which column + where (px relative to the
  // table container). null = closed.
  const [filterPopover, setFilterPopover] = useState<{
    field: string;
    x: number;
    y: number;
  } | null>(null);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const s2Ref = useRef<SpreadSheet | undefined>(undefined);
  // Stable mirror of columnFilters so the headerActionIcons `displayCondition`
  // closure stays current without rebuilding the `options` memo per keystroke.
  const columnFiltersRef = useRef(columnFilters);
  // Timestamp of the last funnel-icon click, used to suppress the header-click
  // sort that S2 also fires for the same pointer event.
  const iconClickAtRef = useRef(0);

  // Keep the ref in sync and force S2 to re-evaluate header icons (no data
  // reload) so the active/inactive funnel swaps as filters change.
  useEffect(() => {
    columnFiltersRef.current = columnFilters;
    s2Ref.current?.render(false);
  }, [columnFilters]);

  // Dismiss the header filter popover on any outside mousedown. Clicking
  // another funnel still works: this closes, then S2's icon click reopens
  // it for the new column.
  useEffect(() => {
    if (!filterPopover) return;
    const onDown = (e: MouseEvent) => {
      const t = e.target as HTMLElement | null;
      if (t && t.closest('.ant-popover')) return;
      setFilterPopover(null);
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [filterPopover]);

  // ── Interaction flags from authored config ──────────────────────────────
  const enableFilter = config.enableFilter !== false;
  const enableResize = config.enableResize !== false;

  // ── Data pipeline: cap → global filter → column filter → optional totals
  const visibleCols = useMemo(
    () => columns.filter((c) => !config.columnOverrides?.[c.name]?.hidden),
    [columns, config.columnOverrides],
  );

  const cappedRows = useMemo(
    () => rowsAsObjects.slice(0, config.maxRows),
    [rowsAsObjects, config.maxRows],
  );

  // Small sample used only to sniff string-typed derived date columns.
  const dateSample = useMemo(() => cappedRows.slice(0, 100), [cappedRows]);

  // Numeric columns: drive the Decimals picker and red negatives.
  const numericFields = useMemo(
    () => columns.filter((c) => isNumericType(c.type)).map((c) => c.name),
    [columns],
  );
  const [decimalsChoice, setDecimalsChoice] = useState<DecimalsChoice>('auto');
  const pickedDecimals = decimalsChoice === 'auto' ? null : decimalsChoice;
  // Smart decimals look at every displayed row (not just the date sample),
  // so a fractional value deep in the result still gets decimals.
  const flatProfiles = useMemo(
    () => profileColumns(cappedRows, numericFields),
    [cappedRows, numericFields],
  );

  const filteredRows = useMemo(() => {
    const afterGlobal = applyGlobalFilter(cappedRows, globalFilter);
    return applyColumnFilters(afterGlobal, columnFilters);
  }, [cappedRows, globalFilter, columnFilters]);

  // Client-side sort. Authoritative for the flat table because we own the
  // data array and must sort BEFORE appending the pinned TOTAL row. Pivot
  // mode keeps S2's native sort untouched.
  const sortedFilteredRows = useMemo(() => {
    if (!sortState || viewMode !== 'flat') return filteredRows;
    const col = columns.find((c) => c.name === sortState.field);
    const numeric = col ? isNumericType(col.type) : false;
    const dir = sortState.order === 'asc' ? 1 : -1;
    return [...filteredRows].sort((a, b) => {
      const av = a[sortState.field];
      const bv = b[sortState.field];
      if (av == null && bv == null) return 0;
      if (av == null) return 1; // nulls last
      if (bv == null) return -1;
      if (numeric) return (Number(av) - Number(bv)) * dir;
      return String(av).localeCompare(String(bv)) * dir;
    });
  }, [filteredRows, sortState, viewMode, columns]);

  const renderRows = useMemo(() => {
    // Totals only apply in flat mode. S2's PivotSheet has its own totals
    // config we feed separately via `options.totals`.
    if (viewMode !== 'flat' || !showTotals) return sortedFilteredRows;
    const totalsRow = computeTotalsRow(sortedFilteredRows, visibleCols);
    return totalsRow ? [...sortedFilteredRows, totalsRow] : sortedFilteredRows;
  }, [sortedFilteredRows, viewMode, showTotals, visibleCols]);

  // Per-column header annotations (sort direction + active filter), rendered
  // as a second line of the column header. Only applies in flat mode — pivot
  // headers come from the pivot config dimensions, not these columns.
  const headerAnnotations = useMemo(
    () =>
      viewMode === 'flat'
        ? buildHeaderAnnotations(sortState, columnFilters)
        : {},
    [viewMode, sortState, columnFilters],
  );
  const hasHeaderAnnotation = Object.keys(headerAnnotations).length > 0;

  // ── dataCfg built for whichever mode is active ──────────────────────────
  const dataCfg: S2DataConfig = useMemo(() => {
    if (
      viewMode === 'pivot' &&
      pivot &&
      pivot.rows.length &&
      pivot.values.length
    ) {
      // S2 PivotSheet does not auto-aggregate; we have to roll up duplicate
      // (rows..., cols...) keys ourselves so two flat rows with the same
      // row dimension don't silently collapse to the last value.
      const aggregated = aggregateForPivotSheet(filteredRows, pivot);
      return {
        data: aggregated,
        fields: {
          rows: pivot.rows,
          columns: pivot.cols,
          values: pivot.values.map((v) => v.field),
          valueInCols: true,
        },
        // Pivot cells show aggregated values (sums/averages), so profile
        // those rather than the raw rows.
        meta: buildMeta(
          columns,
          config.columnOverrides,
          dateSample,
          undefined,
          {
            profiles: profileColumns(aggregated, numericFields),
            decimals: pickedDecimals,
          },
        ),
      };
    }
    // We sort `filteredRows` ourselves (sortedFilteredRows memo) BEFORE
    // appending the synthetic TOTAL row, but S2's TableDataSet re-applies
    // any sortParams we pass for the header arrow indicator — which would
    // also re-sort the totals row into the body. A custom sortFunc lets us
    // pin the totals row at the bottom no matter what.
    const sortCol = sortState
      ? columns.find((c) => c.name === sortState.field)
      : undefined;
    const sortNumeric = sortCol ? isNumericType(sortCol.type) : false;
    const sortParams: SortParams | undefined = sortState
      ? [
          {
            sortFieldId: sortState.field,
            sortMethod: sortState.order === 'asc' ? 'ASC' : 'DESC',
            sortFunc: ({ data, sortFieldId, sortMethod }) => {
              if (!data) return [];
              const totals: Array<string | Record<string, any>> = [];
              const rest: Array<string | Record<string, any>> = [];
              for (const r of data) {
                if (
                  typeof r === 'object' &&
                  r &&
                  (r as Record<string, any>)[TOTAL_ROW_MARKER]
                ) {
                  totals.push(r);
                } else {
                  rest.push(r);
                }
              }
              const dir = sortMethod === 'asc' || sortMethod === 'ASC' ? 1 : -1;
              rest.sort((a, b) => {
                const av =
                  typeof a === 'object' && a
                    ? (a as Record<string, any>)[sortFieldId!]
                    : a;
                const bv =
                  typeof b === 'object' && b
                    ? (b as Record<string, any>)[sortFieldId!]
                    : b;
                if (av == null && bv == null) return 0;
                if (av == null) return 1;
                if (bv == null) return -1;
                if (sortNumeric) return (Number(av) - Number(bv)) * dir;
                return String(av).localeCompare(String(bv)) * dir;
              });
              return [...rest, ...totals];
            },
          },
        ]
      : undefined;
    return {
      data: renderRows,
      fields: {
        columns: visibleCols.map((c) => c.name),
      },
      meta: buildMeta(
        columns,
        config.columnOverrides,
        dateSample,
        headerAnnotations,
        { profiles: flatProfiles, decimals: pickedDecimals },
      ),
      // Cosmetic only: our array is already in this order, so S2's
      // TableDataSet re-sort is an idempotent no-op. This just makes S2
      // draw the asc/desc indicator on the header.
      sortParams,
    };
  }, [
    viewMode,
    pivot,
    renderRows,
    filteredRows,
    columns,
    visibleCols,
    config.columnOverrides,
    dateSample,
    sortState,
    headerAnnotations,
    numericFields,
    flatProfiles,
    pickedDecimals,
  ]);

  // ── Theme-derived palette ──────────────────────────────────────────────
  // Author color wins for the header tint (Report path); the preview path
  // (no primaryColor) falls back to the active Appearance preset swatch.
  const headerTint = primaryColor || preset.swatch;
  const isDark = effectiveMode === 'dark';
  const palette = useMemo(
    () =>
      isDark
        ? {
            bg: '#1f1f1f',
            cellBg: '#262626',
            stripe: '#2a2a2a',
            split: '#434343',
            text: '#e6e6e6',
            totalsFill: '#33373d',
          }
        : {
            bg: '#ffffff',
            cellBg: '#ffffff',
            stripe: '#fafafa',
            split: '#e8e8e8',
            text: '#262626',
            totalsFill: '#f0f0f0',
          },
    [isDark],
  );

  // ── Header funnel-icon: open the filter popover anchored to the icon ────
  const openColumnFilter = useCallback((meta: S2Node, event?: Event) => {
    iconClickAtRef.current = Date.now();
    const container = containerRef.current;
    if (!container) return;
    const wrap = container.getBoundingClientRect();
    const evt = event as unknown as
      | { clientX?: number; clientY?: number }
      | undefined;
    let clientX: number;
    let clientY: number;
    if (evt && typeof evt.clientX === 'number') {
      clientX = evt.clientX;
      clientY = evt.clientY as number;
    } else {
      // Fallback: derive from the cell box (canvas coords → viewport).
      const s2 = meta.spreadsheet;
      const canvas = s2?.getCanvasElement?.();
      const rect = canvas?.getBoundingClientRect();
      const scrollX = s2?.facet?.getScrollOffset?.().scrollX ?? 0;
      clientX = (rect?.left ?? wrap.left) + (meta.x - scrollX) + meta.width;
      clientY = (rect?.top ?? wrap.top) + meta.y + meta.height;
    }
    setFilterPopover({
      field: meta.field,
      x: clientX - wrap.left,
      y: clientY - wrap.top,
    });
  }, []);

  // Header click cycles sort none → asc → desc → none (flat mode only).
  // Suppressed briefly after a funnel-icon click (same pointer event).
  const handleColCellClick = useCallback(
    ({ viewMeta }: TargetCellInfo) => {
      if (viewMode !== 'flat') return;
      if (Date.now() - iconClickAtRef.current < 250) return;
      const field = (viewMeta as S2Node)?.field;
      if (!field) return;
      setSortState((prev) => {
        if (!prev || prev.field !== field) return { field, order: 'asc' };
        if (prev.order === 'asc') return { field, order: 'desc' };
        return null;
      });
    },
    [viewMode],
  );

  // ── Custom funnel SVGs registered with S2 ──────────────────────────────
  const customSVGIcons = useMemo<CustomSVGIcon[]>(
    () => [
      { name: S2_ICON_FILTER, src: FUNNEL_OUTLINE },
      { name: S2_ICON_FILTER_ACTIVE, src: FUNNEL_SOLID },
    ],
    [],
  );

  // ── Options ────────────────────────────────────────────────────────────
  const options: SheetComponentOptions = useMemo(() => {
    const headerActionIcons: HeaderActionIcon[] | undefined =
      viewMode === 'flat' && enableFilter
        ? [
            {
              belongsCell: 'colCell',
              // Same SVG, different per-icon fill. Per-icon `fill` wins over
              // the theme `colCell.icon.fill`, so the active variant pops in
              // a bright accent color while the inactive funnel inherits the
              // header text color (#fff on the tinted header).
              icons: [
                { name: S2_ICON_FILTER, position: 'right' },
                {
                  name: S2_ICON_FILTER_ACTIVE,
                  position: 'right',
                  fill: '#fadb14',
                },
              ],
              defaultHide: false,
              // Read live filter state via the ref so this memo (and thus
              // the S2 instance config) isn't rebuilt on every keystroke.
              displayCondition: (meta: S2Node, iconName: string) => {
                const hasFilter = !!columnFiltersRef.current[meta.field];
                return iconName === S2_ICON_FILTER ? !hasFilter : hasFilter;
              },
              onClick: ({ meta, event }) =>
                openColumnFilter(meta, event as Event | undefined),
            },
          ]
        : undefined;
    return {
      width: undefined,
      height: config.height ?? 400,
      showSeriesNumber: false,
      // CRITICAL: s2-react's SheetComponent injects SHEET_COMPONENT_DEFAULT_OPTIONS
      // which flips `showDefaultHeaderActionIcon` to true (opposite of the base
      // S2 default). When on, TableColCell.showSortIcon() returns true and S2's
      // generateIconConfig REPLACES our headerActionIcons with a built-in sort
      // icon (the `SortDown`/`groupAsc`/`groupDesc` triangle) — silently hiding
      // our funnel. Forcing it false here is the only way to let our icons render.
      showDefaultHeaderActionIcon: false,
      customSVGIcons,
      headerActionIcons,
      // Render icons as G Path shapes with a transparent Rect hit area —
      // synchronous, no Blob-URL image load, and reliable click detection.
      // (See node_modules/@antv/s2/esm/common/icons/gui-icon.js tryRenderAsPath.)
      csp: { iconStrategy: 'path' },
      interaction: {
        enableCopy: true,
        selectedCellsSpotlight: true,
        resize: enableResize
          ? { colCellVertical: true, rowCellHorizontal: true }
          : false,
      },
      // Flat sorting is owned by our `sortState` (single source of truth, so
      // it composes with the pinned totals row). Keep S2's built-in sort menu
      // only in pivot mode (sortByMeasure has no client-side equivalent here).
      tooltip: {
        enable: true,
        operation:
          viewMode === 'pivot'
            ? { sort: true, tableSort: true, menu: { items: [] } }
            : { sort: false, tableSort: false, menu: { items: [] } },
      },
      totals: viewMode === 'pivot' && pivot ? buildTotals(pivot) : undefined,
      // Negative numbers in red (values unchanged), incl. the totals row.
      conditions: {
        text: numericFields.map((field) => ({
          field,
          mapping: (value: number | string) => {
            if (value === null || value === undefined || value === '')
              return undefined;
            return Number(value) < 0
              ? {
                  fill:
                    effectiveMode === 'dark'
                      ? NEGATIVE_FILL_DARK
                      : NEGATIVE_FILL_LIGHT,
                }
              : undefined;
          },
        })),
      },
      frozenRowHeader: config.frozenRowHeader !== false,
      style: {
        // When any column has a sort/filter annotation we render the column
        // header as two lines (label \n annotation) — enable wrapping and a
        // taller header. Single-line headers keep the default compact height.
        colCell: hasHeaderAnnotation
          ? {
              heightByField: undefined,
              maxLines: 2,
              wordWrap: true,
              height: 52,
            }
          : { heightByField: undefined },
        // Highlight the appended totals row in flat mode (theme-aware).
        dataCell: {
          fill: (cell: any) => {
            if (cell?.rowData?.[TOTAL_ROW_MARKER]) return palette.totalsFill;
            return undefined;
          },
        } as any,
      },
    };
  }, [
    viewMode,
    pivot,
    config,
    enableResize,
    enableFilter,
    customSVGIcons,
    openColumnFilter,
    palette,
    hasHeaderAnnotation,
    numericFields,
    effectiveMode,
  ]);

  // ── Theming: header tint + full light/dark body/text/gridlines ─────────
  const themeCfg = useMemo<ThemeCfg>(
    () => ({
      theme: {
        background: { color: palette.bg },
        colCell: {
          cell: {
            backgroundColor: headerTint,
            horizontalBorderColor: headerTint,
            verticalBorderColor: headerTint,
          },
          text: { fill: '#ffffff' },
          bolderText: { fill: '#ffffff' },
          // Explicit size + margin: S2's default is `size: 10` which is
          // easy to mistake for a sort caret. 16px reads clearly as a funnel.
          icon: {
            fill: '#ffffff',
            size: 16,
            margin: { top: 8, right: 8, bottom: 8, left: 8 },
          },
        },
        cornerCell: {
          cell: { backgroundColor: headerTint },
          text: { fill: '#ffffff' },
          bolderText: { fill: '#ffffff' },
          icon: { fill: '#ffffff', size: 16 },
        },
        dataCell: {
          cell: {
            backgroundColor: palette.cellBg,
            crossBackgroundColor: palette.stripe,
          },
          text: { fill: palette.text },
          bolderText: { fill: palette.text },
        },
        rowCell: {
          cell: { backgroundColor: palette.cellBg },
          text: { fill: palette.text },
          bolderText: { fill: palette.text },
        },
        splitLine: {
          horizontalBorderColor: palette.split,
          verticalBorderColor: palette.split,
        },
      },
    }),
    [headerTint, palette],
  );

  // ── Render ──────────────────────────────────────────────────────────────
  const toolbar = (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        flexWrap: 'wrap',
        width: '100%',
      }}
    >
      <Space size={8} wrap>
        <Space size={4}>
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            View
          </Typography.Text>
          <ConfigProvider
            theme={{
              components: {
                Segmented: {
                  itemSelectedBg: headerTint,
                  itemSelectedColor: '#ffffff',
                },
              },
            }}
          >
            <Segmented
              value={viewMode}
              onChange={(v) => setViewMode(v as 'flat' | 'pivot')}
              options={[
                { label: 'Flat', value: 'flat', icon: <TableOutlined /> },
                {
                  label: 'Pivot',
                  value: 'pivot',
                  icon: <ApartmentOutlined />,
                },
              ]}
            />
          </ConfigProvider>
        </Space>
        {viewMode === 'pivot' && !authoredPivot && (
          <PivotConfigButton
            columns={visibleCols}
            value={runtimePivot}
            onChange={setRuntimePivot}
          />
        )}
        <Space size={4}>
          <Switch
            size="small"
            checked={showTotals}
            onChange={setShowTotals}
            checkedChildren={<FunctionOutlined />}
            unCheckedChildren={<FunctionOutlined />}
          />
          <Typography.Text style={{ fontSize: 12 }}>Σ Totals</Typography.Text>
        </Space>
        {numericFields.length > 0 && (
          <Tooltip title="Decimal places for number columns. Auto picks 0 for whole numbers, 2 otherwise (4 for small ratios). Not saved.">
            <Space size={4}>
              <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                Decimals
              </Typography.Text>
              <Select
                size="small"
                value={decimalsChoice}
                onChange={(v) => setDecimalsChoice(v as DecimalsChoice)}
                options={DECIMALS_OPTIONS}
                style={{ width: 76 }}
                popupMatchSelectWidth={false}
              />
            </Space>
          </Tooltip>
        )}
        {enableFilter && (
          <Input.Search
            allowClear
            placeholder="Quick filter (all columns)"
            value={globalFilter}
            onChange={(e) => setGlobalFilter(e.target.value)}
            style={{ width: 240 }}
            size="small"
          />
        )}
      </Space>
      {toolbarExtra && <div style={{ marginLeft: 'auto' }}>{toolbarExtra}</div>}
    </div>
  );

  if (
    filteredRows.length === 0 &&
    !globalFilter &&
    !Object.keys(columnFilters).length
  ) {
    return toolbarExtra ? (
      <Space direction="vertical" size={8} style={{ width: '100%' }}>
        {toolbar}
        <Empty description="No data" />
      </Space>
    ) : (
      <Empty description="No data" />
    );
  }

  const needsPivotConfig =
    viewMode === 'pivot' &&
    (!pivot || !pivot.rows.length || !pivot.values.length);

  const filterColumn = filterPopover
    ? columns.find((c) => c.name === filterPopover.field)
    : undefined;

  return (
    <Space direction="vertical" size={8} style={{ width: '100%' }}>
      {toolbar}

      {/* AI-suggested pivot loading state. Shown only on first entry into
          Pivot mode while the LLM is working. */}
      {viewMode === 'pivot' && needsPivotConfig && aiStatus === 'loading' && (
        <div style={{ padding: '24px 0' }}>
          <Typography.Text
            type="secondary"
            style={{ display: 'block', marginBottom: 12 }}
          >
            <RobotOutlined /> Asking AI for a pivot layout…
          </Typography.Text>
          <Skeleton active paragraph={{ rows: 4 }} title={false} />
        </div>
      )}

      {/* AI summary chip — shown once a suggestion has been applied. */}
      {viewMode === 'pivot' && aiStatus === 'ready' && aiSummary && (
        <Tooltip
          title={
            <div>
              <div style={{ fontWeight: 500, marginBottom: 4 }}>
                {aiSummary.description}
              </div>
              <div style={{ opacity: 0.85 }}>{aiSummary.reasoning}</div>
            </div>
          }
        >
          <Tag
            color="processing"
            icon={<RobotOutlined />}
            style={{ marginBottom: 8 }}
          >
            AI suggested pivot
          </Tag>
        </Tooltip>
      )}

      {/* Empty-state prompt when pivot mode selected but not configured */}
      {needsPivotConfig && aiStatus !== 'loading' ? (
        <Empty
          description={
            <span>
              {!pivot || !pivot.rows.length ? (
                <>
                  Pick at least one <b>Row</b> field in <b>Configure pivot</b>{' '}
                  above.
                </>
              ) : (
                <>
                  Pick at least one <b>Value</b> field (with an aggregation) in{' '}
                  <b>Configure pivot</b> above to render the pivot.
                </>
              )}
            </span>
          }
          style={{ padding: '32px 0' }}
        />
      ) : !needsPivotConfig ? (
        <div ref={containerRef} style={{ position: 'relative', width: '100%' }}>
          <SheetComponent
            sheetType={viewMode === 'pivot' ? 'pivot' : 'table'}
            dataCfg={dataCfg}
            options={options}
            themeCfg={themeCfg}
            adaptive={{ width: true, height: false }}
            onMounted={(s) => {
              s2Ref.current = s;
            }}
            onColCellClick={handleColCellClick}
            onScroll={() => setFilterPopover(null)}
          />
          {filterPopover && (
            <Popover
              open
              destroyTooltipOnHide
              placement="bottomRight"
              trigger={[]}
              onOpenChange={(o) => {
                if (!o) setFilterPopover(null);
              }}
              content={
                <ColumnFilterForm
                  columnName={filterPopover.field}
                  columnType={filterColumn?.type}
                  sampleRows={cappedRows}
                  value={columnFilters[filterPopover.field]}
                  sortState={sortState}
                  onApply={(next) =>
                    setColumnFilters((prev) => {
                      const draft = { ...prev };
                      if (next) draft[filterPopover.field] = next;
                      else delete draft[filterPopover.field];
                      return draft;
                    })
                  }
                  onSort={setSortState}
                  onClose={() => setFilterPopover(null)}
                />
              }
            >
              <span
                style={{
                  position: 'absolute',
                  left: filterPopover.x,
                  top: filterPopover.y,
                  width: 0,
                  height: 0,
                }}
              />
            </Popover>
          )}
        </div>
      ) : null}
    </Space>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// PivotConfigButton — on-demand pivot configuration for viewers hitting a
// section that wasn't authored with a pivot layout (e.g. the data-preview
// modal). Saved to component-local state; never mutates the saved section.
// ─────────────────────────────────────────────────────────────────────────────

interface PivotConfigButtonProps {
  columns: ReportData['columns'];
  value?: DataTablePivotConfig;
  onChange: (next: DataTablePivotConfig | undefined) => void;
}

const AGG_OPTIONS: Array<{ value: DataTableAggregationFn; label: string }> = [
  { value: 'sum', label: 'Sum' },
  { value: 'avg', label: 'Average' },
  { value: 'min', label: 'Min' },
  { value: 'max', label: 'Max' },
  { value: 'count', label: 'Count' },
  { value: 'countDistinct', label: 'Count (distinct)' },
];

function PivotConfigButton({
  columns,
  value,
  onChange,
}: PivotConfigButtonProps) {
  const [open, setOpen] = useState(false);
  const current: DataTablePivotConfig = value ?? {
    rows: [],
    cols: [],
    values: [],
    totals: { rowGrandTotals: true },
  };

  // Distinguish categorical vs numeric fields so the row/col dropdowns can
  // hint at the right kind of column. Numeric columns are *better* used as
  // Values, but we still allow them anywhere for flexibility.
  const numericFields = useMemo(
    () =>
      new Set(columns.filter((c) => isNumericType(c.type)).map((c) => c.name)),
    [columns],
  );
  const dimensionOptions = columns.map((c) => ({
    value: c.name,
    label: numericFields.has(c.name) ? `${c.name}  (numeric)` : c.name,
  }));
  const valueOptions = columns.map((c) => ({
    value: c.name,
    label: numericFields.has(c.name) ? c.name : `${c.name}  (text)`,
  }));

  const update = (patch: Partial<DataTablePivotConfig>) =>
    onChange({ ...current, ...patch });

  const addValue = () => {
    // Prefer a numeric field that isn't already a value. Fall back to any.
    const firstNumeric = columns.find(
      (c) =>
        numericFields.has(c.name) &&
        !current.values.some((v) => v.field === c.name),
    );
    const firstAny = columns.find(
      (c) => !current.values.some((v) => v.field === c.name),
    );
    const pick = firstNumeric ?? firstAny;
    if (!pick) return;
    update({
      values: [
        ...current.values,
        {
          field: pick.name,
          aggregation: numericFields.has(pick.name) ? 'sum' : 'count',
        },
      ],
    });
  };

  const reset = () =>
    onChange({
      rows: [],
      cols: [],
      values: [],
      totals: { rowGrandTotals: true },
    });

  const isReady = current.rows.length > 0 && current.values.length > 0;
  const missing: string[] = [];
  if (!current.rows.length) missing.push('Rows');
  if (!current.values.length) missing.push('Values');

  // Surface a warning if the user dragged a numeric measure into a row or
  // column dimension. The pivot still renders, but it usually creates a
  // sparse layout (one column-header per distinct number), which is rarely
  // what a viewer wants — the numeric column probably belongs in Values.
  const numericInRows = current.rows.filter((r) => numericFields.has(r));
  const numericInCols = current.cols.filter((c) => numericFields.has(c));
  const hasNumericDimensionWarning =
    numericInRows.length > 0 || numericInCols.length > 0;

  const content = (
    <div style={{ width: 340 }}>
      <Space direction="vertical" size={8} style={{ width: '100%' }}>
        <div>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            Rows{' '}
            <span style={{ color: 'var(--ant-color-error, #ff4d4f)' }}>*</span>{' '}
            <span style={{ color: 'var(--gray-6)' }}>
              (group by — usually text)
            </span>
          </Typography.Text>
          <Select
            mode="multiple"
            value={current.rows}
            options={dimensionOptions}
            style={{ width: '100%' }}
            placeholder="Pick fields to group rows by"
            size="small"
            onChange={(v) => update({ rows: v as string[] })}
            onSelect={() => {
              // Close the field dropdown after each pick. AntD's multi-select
              // keeps it open by default; for a 320px popover that obscures
              // the rest of the form, so we override.
              (document.activeElement as HTMLElement)?.blur();
            }}
          />
        </div>
        <div>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            Columns{' '}
            <span style={{ color: 'var(--gray-6)' }}>
              (optional — pivot across)
            </span>
          </Typography.Text>
          <Select
            mode="multiple"
            value={current.cols}
            options={dimensionOptions}
            style={{ width: '100%' }}
            placeholder="Optional: pick fields to pivot across"
            size="small"
            onChange={(v) => update({ cols: v as string[] })}
            onSelect={() => {
              (document.activeElement as HTMLElement)?.blur();
            }}
          />
        </div>
        <div>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            Values{' '}
            <span style={{ color: 'var(--ant-color-error, #ff4d4f)' }}>*</span>{' '}
            <span style={{ color: 'var(--gray-6)' }}>
              (measure to aggregate — numeric)
            </span>
          </Typography.Text>
          <Space direction="vertical" size={4} style={{ width: '100%' }}>
            {current.values.map((v, idx) => (
              <Space key={idx} size={4} style={{ width: '100%' }}>
                <Select
                  size="small"
                  value={v.field}
                  options={valueOptions}
                  style={{ width: 150 }}
                  onChange={(val) =>
                    update({
                      values: current.values.map((x, i) =>
                        i === idx ? { ...x, field: val } : x,
                      ),
                    })
                  }
                />
                <Select
                  size="small"
                  value={v.aggregation}
                  options={AGG_OPTIONS}
                  style={{ width: 130 }}
                  onChange={(val) =>
                    update({
                      values: current.values.map((x, i) =>
                        i === idx ? { ...x, aggregation: val } : x,
                      ),
                    })
                  }
                />
                <Button
                  size="small"
                  type="text"
                  danger
                  onClick={() =>
                    update({
                      values: current.values.filter((_, i) => i !== idx),
                    })
                  }
                >
                  ×
                </Button>
              </Space>
            ))}
            <Button
              size="small"
              type={current.values.length === 0 ? 'primary' : 'default'}
              onClick={addValue}
              disabled={!columns.length}
            >
              + Add value
            </Button>
          </Space>
        </div>
        <div>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            Totals
          </Typography.Text>
          <Space>
            <Switch
              size="small"
              checked={!!current.totals?.rowGrandTotals}
              onChange={(v) =>
                update({
                  totals: { ...(current.totals ?? {}), rowGrandTotals: v },
                })
              }
            />
            <Typography.Text style={{ fontSize: 12 }}>
              Row grand
            </Typography.Text>
            <Switch
              size="small"
              checked={!!current.totals?.colGrandTotals}
              onChange={(v) =>
                update({
                  totals: { ...(current.totals ?? {}), colGrandTotals: v },
                })
              }
            />
            <Typography.Text style={{ fontSize: 12 }}>
              Col grand
            </Typography.Text>
          </Space>
        </div>

        {/* Inline warning when numeric fields are used as dimensions */}
        {hasNumericDimensionWarning && (
          <div
            style={{
              fontSize: 11,
              color: 'var(--orange-7, #d46b08)',
              background: 'var(--orange-1, #fff7e6)',
              border: '1px solid var(--orange-3, #ffd591)',
              padding: '4px 8px',
              borderRadius: 4,
              lineHeight: 1.4,
            }}
          >
            <strong>Heads up:</strong>{' '}
            {[...numericInRows, ...numericInCols].join(', ')}{' '}
            {numericInRows.length + numericInCols.length === 1 ? 'is' : 'are'}{' '}
            numeric. Numeric fields are usually <b>Values</b> (with an
            aggregation), not Row/Column dimensions — using them here will
            create one column per distinct number.
          </div>
        )}

        {/* Status + actions footer */}
        <div
          style={{
            borderTop: '1px solid var(--gray-3, #f0f0f0)',
            paddingTop: 8,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <Typography.Text
            style={{
              fontSize: 12,
              color: isReady
                ? 'var(--green-6, #52c41a)'
                : 'var(--ant-color-error, #ff4d4f)',
            }}
          >
            {isReady
              ? '✓ Ready to render'
              : `Add ${missing.join(' + ')} to render`}
          </Typography.Text>
          <Space size={4}>
            <Button size="small" onClick={reset}>
              Reset
            </Button>
            <Button
              size="small"
              type="primary"
              disabled={!isReady}
              onClick={() => setOpen(false)}
            >
              Apply
            </Button>
          </Space>
        </div>
      </Space>
    </div>
  );

  return (
    <Popover
      content={content}
      title="Configure pivot"
      trigger="click"
      open={open}
      onOpenChange={setOpen}
      placement="bottomLeft"
    >
      <Button
        size="small"
        icon={<SettingOutlined />}
        type={
          value && value.rows.length && value.values.length
            ? 'default'
            : 'primary'
        }
      >
        Configure pivot
      </Button>
    </Popover>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// ColumnFilterForm — the content of the per-column header funnel popover.
// Text columns get a "contains" box; numeric columns get a min/max range.
// Also hosts the per-column sort controls.
// ─────────────────────────────────────────────────────────────────────────────

interface ColumnFilterFormProps {
  columnName: string;
  columnType?: string;
  sampleRows: Array<Record<string, any>>;
  value?: ColumnFilter;
  sortState: SortState;
  onApply: (next: ColumnFilter | undefined) => void;
  onSort: (next: SortState) => void;
  onClose: () => void;
}

function ColumnFilterForm({
  columnName,
  columnType,
  sampleRows,
  value,
  sortState,
  onApply,
  onSort,
  onClose,
}: ColumnFilterFormProps) {
  const numeric = isNumericType(columnType);

  const [text, setText] = useState(
    value && value.kind === 'text' ? value.contains : '',
  );
  const [min, setMin] = useState<number | null>(
    value && value.kind === 'number' ? value.min : null,
  );
  const [max, setMax] = useState<number | null>(
    value && value.kind === 'number' ? value.max : null,
  );

  const range = useMemo(() => {
    if (!numeric) return null;
    let lo = Infinity;
    let hi = -Infinity;
    for (const r of sampleRows) {
      const n = Number(r[columnName]);
      if (Number.isFinite(n)) {
        if (n < lo) lo = n;
        if (n > hi) hi = n;
      }
    }
    return Number.isFinite(lo) ? { lo, hi } : null;
  }, [numeric, sampleRows, columnName]);

  const activeOrder =
    sortState && sortState.field === columnName ? sortState.order : null;

  const applyFilter = () => {
    if (numeric) {
      if (min == null && max == null) onApply(undefined);
      else onApply({ kind: 'number', min, max });
    } else {
      const v = text.trim();
      onApply(v ? { kind: 'text', contains: v } : undefined);
    }
    onClose();
  };

  const clearFilter = () => {
    setText('');
    setMin(null);
    setMax(null);
    onApply(undefined);
    onClose();
  };

  return (
    <div style={{ width: 240 }}>
      <Space direction="vertical" size={8} style={{ width: '100%' }}>
        <div>
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            Sort
          </Typography.Text>
          <Space size={4} style={{ display: 'flex', marginTop: 4 }}>
            <Button
              size="small"
              icon={<SortAscendingOutlined />}
              type={activeOrder === 'asc' ? 'primary' : 'default'}
              onClick={() => {
                onSort({ field: columnName, order: 'asc' });
                onClose();
              }}
            >
              Asc
            </Button>
            <Button
              size="small"
              icon={<SortDescendingOutlined />}
              type={activeOrder === 'desc' ? 'primary' : 'default'}
              onClick={() => {
                onSort({ field: columnName, order: 'desc' });
                onClose();
              }}
            >
              Desc
            </Button>
            <Button
              size="small"
              disabled={!activeOrder}
              onClick={() => {
                onSort(null);
                onClose();
              }}
            >
              Clear
            </Button>
          </Space>
        </div>

        <div
          style={{
            borderTop: '1px solid var(--gray-3, #f0f0f0)',
            paddingTop: 8,
          }}
        >
          <Typography.Text type="secondary" style={{ fontSize: 11 }}>
            {numeric ? 'Range' : 'Filter'}
          </Typography.Text>
          {numeric ? (
            <Space size={4} style={{ display: 'flex', marginTop: 4 }}>
              <InputNumber
                size="small"
                placeholder={range ? String(range.lo) : 'Min'}
                value={min}
                onChange={(v) => setMin(v as number | null)}
                style={{ width: 100 }}
              />
              <span style={{ color: 'var(--gray-6)' }}>–</span>
              <InputNumber
                size="small"
                placeholder={range ? String(range.hi) : 'Max'}
                value={max}
                onChange={(v) => setMax(v as number | null)}
                style={{ width: 100 }}
              />
            </Space>
          ) : (
            <Input
              size="small"
              autoFocus
              allowClear
              placeholder={`Contains…`}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onPressEnter={applyFilter}
              style={{ marginTop: 4 }}
            />
          )}
        </div>

        <div
          style={{
            borderTop: '1px solid var(--gray-3, #f0f0f0)',
            paddingTop: 8,
            display: 'flex',
            justifyContent: 'flex-end',
            gap: 4,
          }}
        >
          <Button size="small" onClick={clearFilter}>
            Clear
          </Button>
          <Button size="small" type="primary" onClick={applyFilter}>
            Apply
          </Button>
        </div>
      </Space>
    </div>
  );
}
