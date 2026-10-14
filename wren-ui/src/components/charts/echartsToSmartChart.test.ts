import { echartsToSmartChart } from './echartsToSmartChart';

describe('echartsToSmartChart', () => {
  it('converts a simple bar chart with paired xAxis.data + series.data', () => {
    const result = echartsToSmartChart({
      xAxis: { type: 'category', data: ['Mon', 'Tue', 'Wed'] },
      yAxis: { type: 'value' },
      series: [{ type: 'bar', data: [120, 200, 150], name: 'Sales' }],
    });
    expect(result).not.toBeNull();
    expect(result!.style).toBe('BAR');
    expect(result!.xAxis).toBe('x');
    expect(result!.yAxis).toBe('Sales');
    expect(result!.rows).toHaveLength(3);
    expect(result!.rows[0]).toEqual({ x: 'Mon', Sales: 120 });
  });

  it('maps line charts with areaStyle to AREA', () => {
    const result = echartsToSmartChart({
      xAxis: { data: ['A', 'B'] },
      series: [{ type: 'line', data: [1, 2], areaStyle: {} }],
    });
    expect(result!.style).toBe('AREA');
  });

  it('maps plain line charts to LINE', () => {
    const result = echartsToSmartChart({
      xAxis: { data: ['A', 'B'] },
      series: [{ type: 'line', data: [1, 2] }],
    });
    expect(result!.style).toBe('LINE');
  });

  it('handles xAxis as an array of axis configs', () => {
    const result = echartsToSmartChart({
      xAxis: [{ type: 'category', data: ['X', 'Y'] }],
      series: [{ type: 'bar', data: [10, 20] }],
    });
    expect(result!.rows).toEqual([
      { x: 'X', y: 10 },
      { x: 'Y', y: 20 },
    ]);
  });

  it('handles series.data as {name, value} objects', () => {
    const result = echartsToSmartChart({
      series: [
        {
          type: 'bar',
          data: [
            { name: 'Alpha', value: 5 },
            { name: 'Beta', value: 7 },
          ],
        },
      ],
    });
    expect(result!.rows).toEqual([
      { x: 'Alpha', y: 5 },
      { x: 'Beta', y: 7 },
    ]);
  });

  it('unwraps series.data entries that are {value} objects when xAxis.data is present', () => {
    const result = echartsToSmartChart({
      xAxis: { data: ['A', 'B'] },
      series: [{ type: 'bar', data: [{ value: 1 }, { value: 2 }] }],
    });
    expect(result!.rows).toEqual([
      { x: 'A', y: 1 },
      { x: 'B', y: 2 },
    ]);
  });

  it('returns null for pie charts (unsupported)', () => {
    const result = echartsToSmartChart({
      series: [{ type: 'pie', data: [{ name: 'A', value: 1 }] }],
    });
    expect(result).toBeNull();
  });

  it('returns null for scatter charts (unsupported)', () => {
    const result = echartsToSmartChart({
      series: [
        {
          type: 'scatter',
          data: [
            [1, 2],
            [3, 4],
          ],
        },
      ],
    });
    expect(result).toBeNull();
  });

  it('returns null for null or empty options', () => {
    expect(echartsToSmartChart(null)).toBeNull();
    expect(echartsToSmartChart(undefined)).toBeNull();
    expect(echartsToSmartChart({})).toBeNull();
  });
});
