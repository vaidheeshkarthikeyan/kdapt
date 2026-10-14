import {
  buildCellFormatter,
  parseDecimalType,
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
      { name: 'sales', type: 'decimal128(9,2)' },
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
  it('preserves timestamp with time', () => {
    const f = buildCellFormatter(
      { name: 'd', type: 'timestamp[ns]' },
      undefined,
    );
    expect(f('2026-01-15 12:34:56')).toBe('2026-01-15 12:34:56');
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
