import { DataTableColumnFormat, DataTableColumnOverride } from './types';
import { DEFAULT_CURRENCY_SYMBOL, resolveCurrency } from '@/utils/amountFormat';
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

export function resolveEffectiveFormat(
  col: ReportColumn,
  override: DataTableColumnOverride | undefined,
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
  if (amountCfg) format = 'currency';

  let decimalPlaces: number | undefined;
  if (override?.decimalPlaces != null) {
    decimalPlaces = override.decimalPlaces;
  } else if (format === 'currency') {
    decimalPlaces = amountCfg?.decimalPlaces ?? 2;
  } else if (decimal) {
    decimalPlaces = decimal.scale;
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
): (val: unknown) => string {
  const eff = resolveEffectiveFormat(col, override);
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
