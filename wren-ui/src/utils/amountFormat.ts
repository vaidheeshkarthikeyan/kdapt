// amountFormat.ts
// Heuristic (+ explicit-tag) detection of monetary "amount" columns so they
// render with a fixed number of decimals and a currency symbol instead of
// raw 6–8 decimal doubles.
//
// Two signals, in priority order:
//   1. An explicit semantic tag on the column (`semanticType`/`currency`),
//      produced by the AI semantics pipeline or set manually in the model.
//      This wins and also works for oddly-named columns.
//   2. A name heuristic. Because aggregate result columns inherit a money
//      noun in their alias (e.g. SUM(sales_amount) AS total_sales), matching
//      on the *name* automatically covers SUM/AVG/etc. totals too.
//
// Configuration is via build-time NEXT_PUBLIC_* env (the project's flag
// convention). Referenced statically so Next.js can inline them.

const RAW_ENABLED = process.env.NEXT_PUBLIC_AMOUNT_FORMAT_ENABLED;
// Default ON: this is a display-quality fix. Only an explicit "false" disables.
export const AMOUNT_FORMAT_ENABLED = RAW_ENABLED !== 'false';

export const DEFAULT_CURRENCY_SYMBOL =
  process.env.NEXT_PUBLIC_DEFAULT_CURRENCY_SYMBOL ?? '';

const RAW_DECIMALS = Number(process.env.NEXT_PUBLIC_AMOUNT_DECIMALS);
export const AMOUNT_DECIMALS =
  Number.isFinite(RAW_DECIMALS) && RAW_DECIMALS >= 0 ? RAW_DECIMALS : 2;

// Default decimals for computed (non-money) numbers such as AVG results or
// ratios, which Postgres returns as decimal(38,9). See dataTableFormatters.
const RAW_NUMBER_DECIMALS_STR = process.env.NEXT_PUBLIC_NUMBER_DECIMALS;
const RAW_NUMBER_DECIMALS = Number(RAW_NUMBER_DECIMALS_STR);
export const NUMBER_DECIMALS =
  RAW_NUMBER_DECIMALS_STR?.trim() &&
  Number.isInteger(RAW_NUMBER_DECIMALS) &&
  RAW_NUMBER_DECIMALS >= 0 &&
  RAW_NUMBER_DECIMALS <= 10
    ? RAW_NUMBER_DECIMALS
    : 2;

// Money nouns. Kept as whole tokens (never substring) so "network" does not
// match "net" and "incomes" still matches "income".
const MONEY_TOKENS = new Set([
  'amount',
  'amt',
  'price',
  'cost',
  'costs',
  'revenue',
  'sale',
  'sales',
  'salary',
  'salaries',
  'wage',
  'wages',
  'payroll',
  'fee',
  'fees',
  'charge',
  'charges',
  'payment',
  'payments',
  'expense',
  'expenses',
  'expenditure',
  'profit',
  'margin',
  'balance',
  'discount',
  'tax',
  'taxes',
  'vat',
  'gst',
  'gross',
  'net',
  'budget',
  'spend',
  'spent',
  'spending',
  'paid',
  'payable',
  'receivable',
  'refund',
  'deposit',
  'withdrawal',
  'turnover',
  'income',
  'incomes',
  'earning',
  'earnings',
  'cashflow',
  'premium',
  'invoice',
  'invoiced',
  'billing',
  'billed',
  'subtotal',
  'fare',
  'toll',
  'rent',
  'commission',
  'bonus',
  'dividend',
  'interest',
  'principal',
  'loan',
  'debt',
  'credit',
  'debit',
  'mrr',
  'arr',
  'gmv',
  'aov',
  'ltv',
  'capex',
  'opex',
  'usd',
  'eur',
  'gbp',
  'inr',
  'currency',
]);

// Split a column name into lowercase word tokens, handling snake_case,
// kebab-case, spaces and camelCase ("totalSalesAmount" -> total sales amount).
export function tokenize(name: string): string[] {
  return name
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean);
}

// Strong disqualifiers: a money word next to one of these almost always
// means a rate/ratio/identifier/count, not a currency value
// (discount_rate, tax_percentage, cost_id, payment_count, price_index...).
const NON_MONEY_TOKENS = new Set([
  'rate',
  'ratio',
  'percent',
  'percentage',
  'pct',
  'id',
  'code',
  'count',
  'qty',
  'quantity',
  'number',
  'num',
  'index',
  'score',
  'flag',
  'type',
  'status',
  'rank',
  'year',
  'age',
]);

/** Heuristic: does this column name look like a monetary amount? */
export function isAmountColumnName(name: string | undefined | null): boolean {
  if (!name) return false;
  const tokens = tokenize(name);
  if (tokens.some((t) => NON_MONEY_TOKENS.has(t))) return false;
  for (const tok of tokens) {
    if (MONEY_TOKENS.has(tok)) return true;
    // tolerate simple plurals not enumerated above (e.g. "premiums")
    if (
      tok.length > 3 &&
      tok.endsWith('s') &&
      MONEY_TOKENS.has(tok.slice(0, -1))
    )
      return true;
  }
  return false;
}

// "Derived delta" words. A column named like a difference/growth/period-over-
// period change carries no money word itself, but when the same result set
// also contains a real currency column the delta is almost always in the same
// unit (e.g. Total_Sales + Month_Over_Month_Change). Subtraction of amounts
// is still an amount; ratios/percentages are excluded via NON_MONEY_TOKENS.
const DELTA_TOKENS = new Set([
  'change',
  'delta',
  'diff',
  'difference',
  'growth',
  'decline',
  'increase',
  'decrease',
  'variance',
  'var',
  'movement',
  'swing',
  'gap',
  'mom',
  'yoy',
  'qoq',
  'wow',
  'pop', // period-over-period
  'gain',
  'loss',
]);

function isDeltaColumnName(name: string | undefined | null): boolean {
  if (!name) return false;
  const tokens = tokenize(name);
  if (tokens.some((t) => NON_MONEY_TOKENS.has(t))) return false;
  return tokens.some((t) => DELTA_TOKENS.has(t));
}

/**
 * Classify a whole result set. Returns the set of column names that should
 * render as currency: every column whose name looks monetary, plus —
 * only when at least one such column exists — any "delta-like" column
 * (Month_Over_Month_Change, Growth, Variance, ...). Sibling context is what
 * lets us catch derived amount columns that carry no money word themselves.
 */
export function collectAmountColumns(
  columns: Array<{ name?: string | null }>,
): Set<string> {
  const out = new Set<string>();
  if (!AMOUNT_FORMAT_ENABLED) return out;
  for (const c of columns) {
    if (c?.name && isAmountColumnName(c.name)) out.add(c.name);
  }
  if (out.size === 0) return out; // no money anchor → don't guess deltas
  for (const c of columns) {
    if (c?.name && !out.has(c.name) && isDeltaColumnName(c.name))
      out.add(c.name);
  }
  return out;
}

/**
 * Resolve whether a column should be treated as currency.
 * `semanticType`/`currency` (from MDL/AI) take precedence over the heuristic.
 * Returns null when amount formatting is disabled or the column is not money.
 */
export function resolveCurrency(
  name: string | undefined | null,
  opts?: { semanticType?: string | null; currency?: string | null },
): { decimalPlaces: number; prefix: string } | null {
  if (!AMOUNT_FORMAT_ENABLED) return null;

  const explicit = (opts?.semanticType || '').toLowerCase();
  const isExplicitMoney =
    explicit === 'currency' || explicit === 'amount' || explicit === 'money';
  const isExplicitlyNotMoney = explicit !== '' && !isExplicitMoney; // e.g. "percent", "count", "id"

  if (isExplicitlyNotMoney) return null;
  if (!isExplicitMoney && !isAmountColumnName(name)) return null;

  return {
    decimalPlaces: AMOUNT_DECIMALS,
    // A per-column currency code/symbol from the model wins over the global.
    prefix: opts?.currency || DEFAULT_CURRENCY_SYMBOL,
  };
}
