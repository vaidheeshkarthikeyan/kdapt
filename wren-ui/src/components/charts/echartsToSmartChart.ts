// echartsToSmartChart.ts
// Adapter from the ECharts `option` JSON that the LLM produces into the
// flat { rows, xAxis, yAxis, style } contract AntDesignSmartChart consumes.
// Keeps the LLM pipeline unchanged (it still emits ECharts option) while the
// runtime renderer flips to Ant Design Plots.

import type { SmartChartStyle } from './smartChartTypes';

type EChartsOption = Record<string, any>;
type DataRow = Record<string, any>;

interface AdapterResult {
  rows: DataRow[];
  xAxis: string;
  yAxis: string;
  style: SmartChartStyle;
}

const DEFAULT_X_FIELD = 'x';
const DEFAULT_Y_FIELD = 'y';

const firstAxisData = (axis: unknown): unknown[] | null => {
  if (Array.isArray(axis)) {
    const first = axis.find((a) => Array.isArray(a?.data));
    return first ? (first.data as unknown[]) : null;
  }
  if (axis && typeof axis === 'object' && Array.isArray((axis as any).data)) {
    return (axis as any).data as unknown[];
  }
  return null;
};

const firstSeries = (series: unknown): Record<string, any> | null => {
  if (Array.isArray(series) && series.length) {
    return series[0] as Record<string, any>;
  }
  if (series && typeof series === 'object')
    return series as Record<string, any>;
  return null;
};

const detectStyle = (
  seriesType: string | undefined,
  areaStyle: unknown,
): SmartChartStyle | null => {
  const t = (seriesType || '').toLowerCase();
  if (t === 'bar') return 'BAR';
  if (t === 'line') return areaStyle ? 'AREA' : 'LINE';
  if (t === 'area') return 'AREA';
  // scatter, pie, etc. fall through — unsupported by AntDesignSmartChart's
  // statistical branch.
  return null;
};

/**
 * Attempts to convert an ECharts option into a flat row/field contract
 * suitable for AntDesignSmartChart. Returns null when the option doesn't map
 * cleanly (e.g. pie/scatter/dataset-based specs) — callers should fall back
 * to rendering raw ECharts in that case.
 */
export function echartsToSmartChart(
  option: EChartsOption | null | undefined,
): AdapterResult | null {
  if (!option) return null;

  const series = firstSeries(option.series);
  if (!series || !Array.isArray(series.data)) return null;

  const style = detectStyle(series.type, series.areaStyle);
  if (!style) return null;

  // Derive field names — use the series `name` for y-field if available,
  // else fall back to generic "y". x-axis field is always "category" since
  // ECharts' category-axis data is anonymous.
  const xField = DEFAULT_X_FIELD;
  const yField = (series.name && String(series.name)) || DEFAULT_Y_FIELD;

  const xData = firstAxisData(option.xAxis);
  const yData = series.data;

  // Case A: paired xAxis.data + series.data arrays (most common LLM output).
  if (Array.isArray(xData) && xData.length === yData.length) {
    const rows: DataRow[] = xData.map((x, i) => ({
      [xField]: x,
      [yField]:
        typeof yData[i] === 'object' &&
        yData[i] !== null &&
        'value' in (yData[i] as any)
          ? (yData[i] as any).value
          : yData[i],
    }));
    return { rows, xAxis: xField, yAxis: yField, style };
  }

  // Case B: series.data is an array of {name, value} pairs (ECharts is
  // flexible about this even for bar/line when no xAxis.data is given).
  if (
    yData.every(
      (d: any) => d && typeof d === 'object' && 'name' in d && 'value' in d,
    )
  ) {
    const rows: DataRow[] = (yData as any[]).map((d) => ({
      [xField]: d.name,
      [yField]: d.value,
    }));
    return { rows, xAxis: xField, yAxis: yField, style };
  }

  return null;
}
