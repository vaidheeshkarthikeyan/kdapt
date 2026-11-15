import {
  buildCellFormatter,
  isPercentColumnName,
  parseDecimalType,
  profileNumericColumn,
  resolveEffectiveFormat,
  isTimestampType,
  isNumericType,
} from './dataTableFormatters';

describe('parseDecimalType', () => {
  it('parses decimal128(9, 2)', () => {
    expect(parseDecimalType('decimal128(9, 2)')).toEqual({
      precision: 9,
      scale: 2,
    });
  });
  it('parses decimal(9,4) without bit width', () => {
    expect(parseDecimalType('decimal(9,4)')).toEqual({
      precision: 9,
      scale: 4,
    });
  });
  it('returns null for non-decimal', () => {
    expect(parseDecimalType('int64')).toBeNull();
  });
});

describe('type detectors', () => {
  it('detects timestamp types', () => {
    expect(isTimestampType('timestamp[ns]')).toBe(true);
    expect(isTimestampType('timestamp[ns, tz=UTC]')).toBe(true);
    expect(isTimestampType('date32')).toBe(false);
  });
  it('detects numeric types', () => {
    expect(isNumericType('int64')).toBe(true);
    expect(isNumericType('float64')).toBe(true);
    expect(isNumericType('decimal128(9,2)')).toBe(true);
    expect(isNumericType('string')).toBe(false);
  });
});

describe('resolveEffectiveFormat', () => {
  it('auto-aligns numeric columns right', () => {
    const eff = resolveEffectiveFormat(
      { name: 'weight_kg', type: 'decimal128(9,2)' },
      undefined,
    );
    expect(eff.align).toBe('right');
    expect(eff.format).toBe('decimal');
    expect(eff.decimalPlaces).toBe(2);
  });
  it('uses override label over column name', () => {
    const eff = resolveEffectiveFormat(
      { name: 'sales' },
      { label: 'Sales ($)' },
    );
    expect(eff.label).toBe('Sales ($)');
  });
  it('respects explicit align override', () => {
    const eff = resolveEffectiveFormat(
      { name: 'x', type: 'int64' },
      { align: 'left' },
    );
    expect(eff.align).toBe('left');
  });
});

describe('buildCellFormatter', () => {
  it('formats decimal using scale from type', () => {
    const f = buildCellFormatter(
      { name: 'x', type: 'decimal128(9,2)' },
      undefined,
    );
    expect(f(12.345)).toBe('12.35');
    expect(f(null)).toBe('');
  });
  it('applies prefix and suffix', () => {
    const f = buildCellFormatter(
      { name: 'x', type: 'int64' },
      { prefix: '$', suffix: ' USD' },
    );
    expect(f(100)).toBe('$100 USD');
  });
  it('formats timestamp midnight as YYYY-MM-DD', () => {
    const f = buildCellFormatter(
      { name: 'd', type: 'timestamp[ns]' },
      undefined,
    );
    expect(f('2026-01-15 00:00:00.000000')).toBe('2026-01-15');
  });
  it('renders timestamps date-only by default (NEXT_PUBLIC_DATE_SHOW_TIME off)', () => {
    const f = buildCellFormatter(
      { name: 'd', type: 'timestamp[ns]' },
      undefined,
    );
    expect(f('2026-01-15 12:34:56')).toBe('2026-01-15');
  });
  it('formats percent with default 2 decimals', () => {
    const f = buildCellFormatter(
      { name: 'x', type: 'float64' },
      { format: 'percent' },
    );
    expect(f(0.42)).toBe('0.42%');
  });
  it('returns empty for null / undefined / empty', () => {
    const f = buildCellFormatter({ name: 'x' }, undefined);
    expect(f(null)).toBe('');
    expect(f(undefined)).toBe('');
    expect(f('')).toBe('');
  });
});

describe('smart decimals for computed numbers', () => {
  // Postgres returns AVG / ratio results as decimal(38,9).
  const WIDE = 'decimal128(38, 9)';

  it('profiles a column', () => {
    expect(profileNumericColumn([31.5, 28, null, '', 14])).toEqual({
      hasValues: true,
      allIntegers: false,
      maxAbs: 31.5,
    });
    expect(profileNumericColumn([null, undefined]).hasValues).toBe(false);
  });

  it('uses 2 fixed decimals for a fractional wide-decimal column', () => {
    const profile = profileNumericColumn([31.5, 28, 14]);
    const f = buildCellFormatter(
      { name: 'avg_lead_time_days', type: WIDE },
      undefined,
      profile,
    );
    expect(f(31.5)).toBe('31.50');
    expect(f(28)).toBe('28.00');
  });

  it('uses 0 decimals when every value is a whole number', () => {
    const profile = profileNumericColumn([28, 14, 1200]);
    const f = buildCellFormatter(
      { name: 'avg_days', type: WIDE },
      undefined,
      profile,
    );
    expect(f(1200)).toBe('1,200');
  });

  it('uses 4 decimals for small ratios', () => {
    const profile = profileNumericColumn([0.0345, 0.12]);
    const f = buildCellFormatter(
      { name: 'scrap_ratio', type: 'float64' },
      undefined,
      profile,
    );
    expect(f(0.0345)).toBe('0.0345');
  });

  it('falls back to 2 decimals without a profile', () => {
    const f = buildCellFormatter({ name: 'avg_x', type: WIDE }, undefined);
    expect(f(90.666666667)).toBe('90.67');
  });

  it('keeps a declared scale up to 4', () => {
    const f = buildCellFormatter(
      { name: 'unit_weight', type: 'decimal128(12, 3)' },
      undefined,
      profileNumericColumn([1.5]),
    );
    expect(f(1.5)).toBe('1.500');
  });

  it('leaves integer types alone', () => {
    const f = buildCellFormatter({ name: 'orders', type: 'int64' }, undefined);
    expect(f(1234)).toBe('1,234');
  });

  it('honors an explicit decimalPlaces override', () => {
    const f = buildCellFormatter(
      { name: 'avg_x', type: WIDE },
      { decimalPlaces: 3 },
      profileNumericColumn([1.5]),
    );
    expect(f(90.666666667)).toBe('90.667');
  });

  it('keeps currency formatting for money columns', () => {
    const eff = resolveEffectiveFormat(
      { name: 'total_revenue', type: WIDE },
      undefined,
      profileNumericColumn([10]),
    );
    expect(eff.format).toBe('currency');
    expect(eff.decimalPlaces).toBe(2);
  });
});

describe('percent columns', () => {
  it('detects percent names', () => {
    expect(isPercentColumnName('on_time_delivery_rate_pct')).toBe(true);
    expect(isPercentColumnName('MarginPercent')).toBe(true);
    expect(isPercentColumnName('Fill %')).toBe(true);
    expect(isPercentColumnName('rate')).toBe(false);
    expect(isPercentColumnName('script_count')).toBe(false);
  });

  it('shows 1 decimal and a % sign, without scaling', () => {
    const f = buildCellFormatter(
      { name: 'on_time_delivery_rate_pct', type: 'decimal128(38, 9)' },
      undefined,
      profileNumericColumn([90.666666667, 94]),
    );
    expect(f(90.666666667)).toBe('90.7%');
    expect(f(94)).toBe('94.0%');
  });

  it('shows 0 decimals for whole-number percent columns', () => {
    const f = buildCellFormatter(
      { name: 'share_pct', type: 'int64' },
      undefined,
      profileNumericColumn([40, 60]),
    );
    expect(f(40)).toBe('40%');
  });

  it('does not override an explicit format', () => {
    const eff = resolveEffectiveFormat(
      { name: 'growth_pct', type: 'float64' },
      { format: 'number' },
    );
    expect(eff.format).toBe('number');
  });
});
