// dateFormat.ts
// Configurable, timezone-safe formatting of date/datetime columns.
//
// Detection order (strongest first):
//   1. Column data type (DATE / TIMESTAMP / DATETIME) — the data engine
//      reports this, so it's reliable and also covers derived columns that
//      keep a date type (e.g. DATE_TRUNC(...) is still TIMESTAMP).
//   2. Name + value heuristic — for string-typed derived dates (TO_CHAR,
//      string concat, etc.) the column has no date type, so we fall back to
//      a date-ish name AND a value that actually parses as a date.
//
// Output format comes from build-time NEXT_PUBLIC_* env (same flag
// convention as amountFormat). dayjs is used so the format string can be any
// dayjs pattern. Parsing is done off the literal Y-M-D[ H:m:s] components so
// the displayed day never drifts across timezones (the old code used
// `new Date(s).toISOString()` which shifts non-midnight values).

import dayjs from 'dayjs';
import customParseFormat from 'dayjs/plugin/customParseFormat';

dayjs.extend(customParseFormat);

const RAW_ENABLED = process.env.NEXT_PUBLIC_DATE_FORMAT_ENABLED;
// Default ON; only an explicit "false" disables.
export const DATE_FORMAT_ENABLED = RAW_ENABLED !== 'false';

export const DATE_FORMAT = process.env.NEXT_PUBLIC_DATE_FORMAT || 'YYYY-MM-DD';
export const DATETIME_FORMAT =
  process.env.NEXT_PUBLIC_DATETIME_FORMAT || 'YYYY-MM-DD HH:mm';
// When false, TIMESTAMP/datetime columns render date-only with DATE_FORMAT.
export const DATE_SHOW_TIME = process.env.NEXT_PUBLIC_DATE_SHOW_TIME === 'true';

export type DateKind = 'date' | 'datetime';

// ── Type detection (kept local to avoid a cycle with dataTableFormatters) ──
export function isDateTypeStr(typeStr: string | undefined | null): boolean {
  return !!typeStr && /^date\b/i.test(typeStr.trim());
}
export function isDatetimeTypeStr(typeStr: string | undefined | null): boolean {
  return !!typeStr && /^(timestamp|datetime)\b/i.test(typeStr.trim());
}

// ── Name heuristic (only used for string-typed derived dates) ──────────────
const DATE_TOKENS = new Set([
  'date',
  'dates',
  'dt',
  'datetime',
  'timestamp',
  'time',
  'day',
  'month',
  'mon',
  'week',
  'wk',
  'quarter',
  'qtr',
  'year',
  'yr',
  'period',
  'created',
  'updated',
  'modified',
  'inserted',
  'posted',
  'ordered',
  'shipped',
  'invoiced',
  'paid',
  'due',
  'start',
  'end',
  'from',
  'to',
  'asof',
  'expiry',
  'expiration',
  'expires',
  'effective',
  'birthdate',
  'dob',
  'doj',
]);

function tokenize(name: string): string[] {
  return name
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean);
}

export function isDateColumnName(name: string | undefined | null): boolean {
  if (!name) return false;
  return tokenize(name).some((t) => DATE_TOKENS.has(t));
}

// ── Parsing ────────────────────────────────────────────────────────────────
// Accepts the shapes the ibis/wren engine emits:
//   2026-01-15
//   2026-01-15 13:45:00            2026-01-15 13:45:00.000000
//   2026-01-15T13:45:00[.fff][Z|±hh:mm]
//   2026/01/15
const DATE_RE =
  /^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[ T](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?(?:\.\d+)?\s*(Z|[+-]\d{2}:?\d{2})?)?$/;

interface ParsedDate {
  d: dayjs.Dayjs;
  hasTime: boolean;
  isMidnight: boolean;
}

export function parseDbDate(value: unknown): ParsedDate | null {
  if (value == null || value === '') return null;

  // Real Date instances / epoch millis
  if (value instanceof Date) {
    const d = dayjs(value);
    if (!d.isValid()) return null;
    const hasTime = d.hour() !== 0 || d.minute() !== 0 || d.second() !== 0;
    return { d, hasTime, isMidnight: !hasTime };
  }

  const s = String(value).trim();
  const m = s.match(DATE_RE);
  if (!m) return null;

  const [, y, mo, day, hh, mi, ss] = m;
  const hasTime = hh !== undefined;
  // Build from explicit components so no timezone conversion happens.
  const d = dayjs(
    `${y}-${mo.padStart(2, '0')}-${day.padStart(2, '0')}` +
      (hasTime
        ? ` ${hh.padStart(2, '0')}:${(mi ?? '0').padStart(2, '0')}:${(
            ss ?? '0'
          ).padStart(2, '0')}`
        : ''),
    hasTime ? 'YYYY-MM-DD HH:mm:ss' : 'YYYY-MM-DD',
    true,
  );
  if (!d.isValid()) return null;
  const isMidnight =
    !hasTime || (d.hour() === 0 && d.minute() === 0 && d.second() === 0);
  return { d, hasTime, isMidnight };
}

/** True if the value looks like a parseable date/datetime string. */
export function looksLikeDateValue(value: unknown): boolean {
  return parseDbDate(value) !== null;
}

/**
 * Format a single value. `kind` decides whether the time component is
 * eligible: 'date' is always date-only; 'datetime' shows time only when
 * DATE_SHOW_TIME is on. Unparseable input is returned untouched.
 */
export function formatDateValue(value: unknown, kind: DateKind): string {
  if (value == null || value === '') return '';
  if (!DATE_FORMAT_ENABLED) return String(value);
  const parsed = parseDbDate(value);
  if (!parsed) return String(value);
  const wantTime = kind === 'datetime' && DATE_SHOW_TIME && parsed.hasTime;
  return parsed.d.format(wantTime ? DATETIME_FORMAT : DATE_FORMAT);
}

/**
 * Classify a whole result set into the columns that should render as a
 * date/datetime and which kind. Type wins; otherwise a date-ish name plus a
 * sample value that actually parses as a date (so a text "period" column
 * holding "Q1" is left alone).
 */
export function collectDateColumns(
  columns: Array<{ name?: string | null; type?: string | null }>,
  sampleRows?: Array<Record<string, unknown>>,
): Map<string, DateKind> {
  const out = new Map<string, DateKind>();
  if (!DATE_FORMAT_ENABLED) return out;

  const sampleFor = (name: string): unknown => {
    if (!sampleRows) return undefined;
    for (const row of sampleRows) {
      const v = row?.[name];
      if (v != null && v !== '') return v;
    }
    return undefined;
  };

  for (const c of columns) {
    if (!c?.name) continue;
    if (isDatetimeTypeStr(c.type)) {
      out.set(c.name, 'datetime');
      continue;
    }
    if (isDateTypeStr(c.type)) {
      out.set(c.name, 'date');
      continue;
    }
    // String/untyped derived date: require name + a parseable sample value.
    if (isDateColumnName(c.name)) {
      const parsed = parseDbDate(sampleFor(c.name));
      if (parsed) out.set(c.name, parsed.hasTime ? 'datetime' : 'date');
    }
  }
  return out;
}
