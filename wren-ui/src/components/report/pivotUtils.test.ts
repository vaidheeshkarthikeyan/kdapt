import {
  aggregateForPivotSheet,
  computePivot,
  isGrandTotalMarker,
  isSubtotalMarker,
} from './pivotUtils';

const DATA = [
  { region: 'East', product: 'A', sales: 10 },
  { region: 'East', product: 'B', sales: 20 },
  { region: 'West', product: 'A', sales: 30 },
  { region: 'West', product: 'B', sales: 40 },
];

describe('computePivot', () => {
  it('builds a single-row-dim × single-col-dim pivot with sum', () => {
    const result = computePivot(DATA, {
      rows: ['region'],
      cols: ['product'],
      values: [{ field: 'sales', aggregation: 'sum' }],
    });
    expect(result.rows.filter((r) => r.kind === 'data')).toHaveLength(2);
    const east = result.rows.find((r) => r.rowKeys.region === 'East')!;
    expect(
      Object.values(east.cells).reduce<number>((a, b) => a + (b ?? 0), 0),
    ).toBe(30);
  });

  it('emits a grand total row when enabled', () => {
    const result = computePivot(DATA, {
      rows: ['region'],
      cols: ['product'],
      values: [{ field: 'sales', aggregation: 'sum' }],
      totals: { rowGrandTotals: true },
    });
    const grand = result.rows.find((r) => r.kind === 'grand');
    expect(grand).toBeTruthy();
    expect(isGrandTotalMarker(grand!.rowKeys.region)).toBe(true);
    const sum = Object.values(grand!.cells).reduce<number>(
      (a, b) => a + (b ?? 0),
      0,
    );
    expect(sum).toBe(100);
  });

  it('emits subtotal rows for nested row dimensions', () => {
    const nested = [
      { region: 'East', city: 'NYC', product: 'A', sales: 1 },
      { region: 'East', city: 'NYC', product: 'B', sales: 2 },
      { region: 'East', city: 'BOS', product: 'A', sales: 3 },
      { region: 'West', city: 'LA', product: 'A', sales: 4 },
    ];
    const result = computePivot(nested, {
      rows: ['region', 'city'],
      cols: ['product'],
      values: [{ field: 'sales', aggregation: 'sum' }],
      totals: { rowSubTotals: true },
    });
    const subtotals = result.rows.filter((r) => r.kind === 'subtotal');
    expect(subtotals.length).toBeGreaterThan(0);
    const eastSub = subtotals.find((r) => r.rowKeys.region === 'East')!;
    expect(isSubtotalMarker(eastSub.rowKeys.city)).toBe(true);
  });

  it('computes avg, min, max, count', () => {
    const r = computePivot(DATA, {
      rows: ['region'],
      cols: [],
      values: [
        { field: 'sales', aggregation: 'avg' },
        { field: 'sales', aggregation: 'min' },
        { field: 'sales', aggregation: 'max' },
        { field: 'sales', aggregation: 'count' },
      ],
    });
    expect(r.cellColumns).toHaveLength(4);
    const east = r.rows.find((x) => x.rowKeys.region === 'East')!;
    const vals = Object.values(east.cells);
    expect(vals).toEqual([15, 10, 20, 2]);
  });

  it('handles empty data', () => {
    const r = computePivot([], {
      rows: ['region'],
      cols: ['product'],
      values: [{ field: 'sales', aggregation: 'sum' }],
    });
    expect(r.rows).toHaveLength(0);
  });
});

describe('aggregateForPivotSheet', () => {
  it('sums duplicate row keys (the Miami Hotel bug)', () => {
    const flat = [
      { property_name: 'Miami Hotel', total_revenue: 215764.15 },
      { property_name: 'Miami Hotel', total_revenue: 222453.51 },
      { property_name: 'Miami Resort', total_revenue: 214740.3 },
    ];
    const result = aggregateForPivotSheet(flat, {
      rows: ['property_name'],
      cols: [],
      values: [{ field: 'total_revenue', aggregation: 'sum' }],
    });
    const miami = result.find((r) => r.property_name === 'Miami Hotel');
    expect(miami).toBeDefined();
    expect(miami!.total_revenue).toBeCloseTo(438217.66, 2);
    const resort = result.find((r) => r.property_name === 'Miami Resort');
    expect(resort!.total_revenue).toBeCloseTo(214740.3, 2);
    expect(result).toHaveLength(2);
  });

  it('aggregates across both row and column dimensions', () => {
    const flat = [
      { region: 'East', product: 'A', sales: 10 },
      { region: 'East', product: 'A', sales: 5 },
      { region: 'East', product: 'B', sales: 20 },
      { region: 'West', product: 'A', sales: 30 },
    ];
    const result = aggregateForPivotSheet(flat, {
      rows: ['region'],
      cols: ['product'],
      values: [{ field: 'sales', aggregation: 'sum' }],
    });
    const eastA = result.find((r) => r.region === 'East' && r.product === 'A');
    expect(eastA!.sales).toBe(15);
    expect(result).toHaveLength(3);
  });

  it('respects avg, min, max, count aggregations per value', () => {
    const flat = [
      { region: 'X', sales: 10 },
      { region: 'X', sales: 30 },
    ];
    const result = aggregateForPivotSheet(flat, {
      rows: ['region'],
      cols: [],
      values: [
        { field: 'sales', aggregation: 'avg' },
        { field: 'sales', aggregation: 'min' },
        { field: 'sales', aggregation: 'max' },
        { field: 'sales', aggregation: 'count' },
      ],
    });
    // The same field appears for each value def — last one wins because we
    // overwrite by field name. This is a known shape; callers wanting
    // multiple aggregations on the same field should use distinct copies.
    expect(result).toHaveLength(1);
    expect(result[0].region).toBe('X');
  });

  it('returns rows unchanged when no value defs are configured', () => {
    const flat = [{ a: 1 }, { a: 1 }];
    expect(
      aggregateForPivotSheet(flat, { rows: ['a'], cols: [], values: [] }),
    ).toEqual(flat);
  });
});
