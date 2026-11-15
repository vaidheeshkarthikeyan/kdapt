import { DataTableColumnFormat, DataTableColumnOverride } from './types';
import {
  DEFAULT_CURRENCY_SYMBOL,
  NUMBER_DECIMALS,
  resolveCurrency,
  tokenize,
} from '@/utils/amountFormat';
import { formatDateValue } from '@/utils/dateFormat';

export interface ReportColumn {
  name: string;
  type?: string;
  // Optional explicit classification carried from the model/MDL (set by the
  // AI semantics pipeline or manually). When present it overrides the
  // name heuristic in amountFormat.
  semanticType?: string | null;
  currency?: string | null;
}

export interface EffectiveFormat {
  format: DataTableColumnFormat;
  decimalPlaces?: number;
  prefix?: string;
  suffix?: string;
  align: 'left' | 'right' | 'center';
  label: string;
}

export function parseDecimalType(
  typeStr: string | undefined,
): { precision: number; scale: number } | null {
  if (!typeStr) return null;
  const m = typeStr.match(/^decimal\d*\((\d+),\s*(\d+)\)$/i);
  if (!m) return null;
  return { precision: Number(m[1]), scale: Number(m[2]) };
}

export function isTimestampType(typeStr: string | undefined): boolean {
  return !!typeStr && /^timestamp\b/i.test(typeStr);
}

export function isDateType(typeStr: string | undefined): boolean {
  return !!typeStr && /^date\b/i.test(typeStr);
}

export function isNumericType(typeStr: string | undefined): boolean {
  if (!typeStr) return false;
  return (
    /^(int|uint|float|double|decimal)/i.test(typeStr) ||
    !!parseDecimalType(typeStr)
  );
}

// What the rows of one column look like. Lets the formatter pick decimals
// for computed numbers: Postgres returns AVG/ratio results as
// decimal(38,9), and using that scale shows 9 decimals (90.666666667).
export interface NumericProfile {
  hasValues: boolean;
  allIntegers: boolean;
  maxAbs: number;
}

export function profileNumericColumn(
  values: Iterable<unknown>,
): NumericProfile {
  let hasValues = false;
  let allIntegers = true;
  let maxAbs = 0;
  for (const v of values) {
    if (v === null || v === undefined || v === '') continue;
    const n = typeof v === 'number' ? v : Number(v);
    if (!Number.isFinite(n)) continue;
    hasValues = true;
    if (!Number.isInteger(n)) allIntegers = false;
    const a = Math.abs(n);
    if (a > maxAbs) maxAbs = a;
  }
  return { hasValues, allIntegers, maxAbs };
}

// A declared column type such as numeric(12,2) or numeric(12,4) keeps its
// scale. Anything wider (decimal(38,9) from aggregates) is treated as a
// computed number and gets smart decimals instead.
const MAX_DECLARED_SCALE = 4;

function isFractionalType(typeStr: string | undefined): boolean {
  return !!typeStr && /^(float|double|real|numeric|decimal)/i.test(typeStr);
}

/** Same decimals on every row of a column so the digits line up. */
function smartDecimals(profile: NumericProfile | undefined): number {
  if (!profile || !profile.hasValues) return NUMBER_DECIMALS;
  if (profile.allIntegers) return 0;
  if (profile.maxAbs < 1) return Math.max(4, NUMBER_DECIMALS);
  return NUMBER_DECIMALS;
}

const PERCENT_TOKENS = new Set(['pct', 'percent', 'percentage']);

/** Column names like on_time_rate_pct, Margin_Percent, "Fill %". */
export function isPercentColumnName(name: string | undefined | null): boolean {
  if (!name) return false;
  if (name.includes('%')) return true;
  return tokenize(name).some((t) => PERCENT_TOKENS.has(t));
}

export function resolveEffectiveFormat(
  col: ReportColumn,
  override: DataTableColumnOverride | undefined,
  profile?: NumericProfile,
): EffectiveFormat {
  const decimal = parseDecimalType(col.type);
  const timestamp = isTimestampType(col.type);
  const date = isDateType(col.type);
  const numeric = isNumericType(col.type);

  const userPickedFormat = !!override?.format && override.format !== 'auto';

  let format: DataTableColumnFormat = override?.format ?? 'auto';
  if (format === 'auto') {
    if (decimal) format = 'decimal';
    else if (timestamp) format = 'datetime';
    else if (date) format = 'date';
    else if (numeric) format = 'number';
    else format = 'text';
  }

  // Amount/currency auto-upgrade. Only when the user has not explicitly
  // chosen a format and the column resolved to a plain numeric format —
  // monetary columns should show fixed decimals + a currency symbol rather
  // than raw 6–8 decimal doubles. Honors an explicit MDL/AI classification.
  const amountCfg =
    !userPickedFormat && (format === 'number' || format === 'decimal')
      ? resolveCurrency(col.name, {
          semanticType: col.semanticType,
          currency: col.currency,
        })
      : null;
  // Percent auto-detection: the value is already 0–100 (the SQL multiplied
  // it), so only the % sign is added; nothing is scaled.
  let autoPercent = false;
  if (amountCfg) {
    format = 'currency';
  } else if (
    !userPickedFormat &&
    (format === 'number' || format === 'decimal') &&
    isPercentColumnName(col.name)
  ) {
    format = 'percent';
    autoPercent = true;
  }

  let decimalPlaces: number | undefined;
  if (override?.decimalPlaces != null) {
    decimalPlaces = override.decimalPlaces;
  } else if (format === 'currency') {
    decimalPlaces = amountCfg?.decimalPlaces ?? 2;
  } else if (autoPercent) {
    decimalPlaces = profile?.hasValues && profile.allIntegers ? 0 : 1;
  } else if (decimal && decimal.scale <= MAX_DECLARED_SCALE) {
    decimalPlaces = decimal.scale;
  } else if (
    (format === 'number' || format === 'decimal') &&
    (decimal || isFractionalType(col.type))
  ) {
    decimalPlaces = smartDecimals(profile);
  }

  const prefix =
    override?.prefix ??
    (format === 'currency'
      ? amountCfg?.prefix || DEFAULT_CURRENCY_SYMBOL
      : undefined);

  const align: EffectiveFormat['align'] =
    override?.align ??
    (numeric ||
    decimal ||
    format === 'number' ||
    format === 'decimal' ||
    format === 'percent' ||
    format === 'currency'
      ? 'right'
      : 'left');

  return {
    format,
    decimalPlaces,
    prefix,
    suffix: override?.suffix,
    align,
    label: override?.label ?? col.name,
  };
}

// Date formatting is delegated to the configurable, timezone-safe
// dateFormat util (dayjs-based, format from NEXT_PUBLIC_DATE_* env).
function formatDateIsoDay(val: any): string {
  return formatDateValue(val, 'date');
}

function formatDateTime(val: any): string {
  return formatDateValue(val, 'datetime');
}

function formatNumber(val: any, decimalPlaces?: number): string {
  const num = typeof val === 'number' ? val : Number(val);
  if (!isFinite(num)) return String(val);
  // Use Intl grouping so currency / large numbers read as $6,528,547.27
  // instead of $6528547.27. When decimalPlaces is undefined we still
  // group, but let the JS default decide how many fraction digits to show.
  if (typeof decimalPlaces === 'number') {
    return num.toLocaleString('en-US', {
      minimumFractionDigits: decimalPlaces,
      maximumFractionDigits: decimalPlaces,
      useGrouping: true,
    });
  }
  return num.toLocaleString('en-US', { useGrouping: true });
}

/**
 * Returns a string-producing formatter. Returns '' for null/undefined (S2
 * auto-renders blanks nicely); callers that want a "null" placeholder
 * should special-case that themselves.
 */
export function buildCellFormatter(
  col: ReportColumn,
  override?: DataTableColumnOverride,
  profile?: NumericProfile,
): (val: unknown) => string {
  const eff = resolveEffectiveFormat(col, override, profile);
  return (val: unknown) => {
    if (val === null || val === undefined || val === '') return '';
    let body: string;
    switch (eff.format) {
      case 'decimal':
      case 'number':
        body = formatNumber(val, eff.decimalPlaces);
        break;
      case 'percent':
        body = `${formatNumber(val, eff.decimalPlaces ?? 2)}%`;
        break;
      case 'currency':
        body = formatNumber(val, eff.decimalPlaces ?? 2);
        break;
      case 'date':
        body = formatDateIsoDay(val);
        break;
      case 'datetime':
        body = formatDateTime(val);
        break;
      case 'text':
      default:
        body = String(val);
    }
    return `${eff.prefix ?? ''}${body}${eff.suffix ?? ''}`;
  };
}

/** True when the resolved format renders a number (used for red negatives). */
export function isNumericFormat(format: DataTableColumnFormat): boolean {
  return (
    format === 'number' ||
    format === 'decimal' ||
    format === 'percent' ||
    format === 'currency'
  );
}

/** Profile several columns over the rows that will actually be displayed. */
export function profileColumns(
  rows: Array<Record<string, any>>,
  names: string[],
): Map<string, NumericProfile> {
  const out = new Map<string, NumericProfile>();
  for (const name of names) {
    out.set(
      name,
      profileNumericColumn(rows.map((r) => (r ? r[name] : undefined))),
    );
  }
  return out;
}
