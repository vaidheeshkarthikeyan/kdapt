import dynamic from 'next/dynamic';
import { Skeleton } from 'antd';
import type { InboundWeek, GroupRow, OutlookRow, SkuDetail } from './api';
import { Palette, STATUS, gbp, num, weekLabel } from './theme';

// ECharts renders client-side only.
const ReactEcharts = dynamic(() => import('echarts-for-react'), {
  ssr: false,
  loading: () => <Skeleton active paragraph={{ rows: 6 }} />,
}) as any;

export function Chart({
  option,
  height = 300,
}: {
  option: any;
  height?: number;
}) {
  return (
    <ReactEcharts
      option={option}
      style={{ height, width: '100%' }}
      notMerge
      lazyUpdate
    />
  );
}

// Shared anatomy: recessive grid/axes, text in ink tokens, 2px lines,
// crosshair tooltip on time series, legend whenever there are 2+ series.
const base = (p: Palette) => ({
  backgroundColor: 'transparent',
  textStyle: { color: p.ink.secondary, fontFamily: 'inherit' },
  grid: { left: 56, right: 24, top: 40, bottom: 36, containLabel: false },
  legend: {
    top: 0,
    left: 0,
    icon: 'roundRect',
    itemWidth: 14,
    itemHeight: 8,
    textStyle: { color: p.ink.secondary },
  },
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'line', lineStyle: { color: p.ink.muted } },
    backgroundColor: p.ink.tooltip,
    borderColor: p.ink.grid,
    textStyle: { color: p.ink.primary },
  },
});

const valueAxis = (p: Palette, formatter?: (v: number) => string) => ({
  type: 'value',
  splitLine: { lineStyle: { color: p.ink.grid } },
  axisLine: { show: false },
  axisTick: { show: false },
  axisLabel: { color: p.ink.muted, formatter },
});

const weekAxis = (p: Palette, weeks: string[], boundaryGap = false) => ({
  type: 'category',
  data: weeks.map(weekLabel),
  boundaryGap,
  axisLine: { lineStyle: { color: p.ink.grid } },
  axisTick: { show: false },
  axisLabel: { color: p.ink.muted, hideOverlap: true },
});

const line = (
  name: string,
  data: (number | null)[],
  color: string,
  extra: any = {},
) => ({
  name,
  type: 'line',
  data,
  showSymbol: false,
  symbolSize: 8,
  lineStyle: { width: 2, color },
  itemStyle: { color },
  emphasis: { focus: 'series' },
  ...extra,
});

// 80% range drawn as a stacked pair: invisible lower bound + (upper - lower) band.
const band = (
  lower: (number | null)[],
  upper: (number | null)[],
  color: string,
  stack: string,
) => [
  {
    name: '80% range',
    type: 'line',
    data: lower,
    stack,
    lineStyle: { opacity: 0 },
    showSymbol: false,
    silent: true,
    tooltip: { show: false },
  },
  {
    name: '80% range',
    type: 'line',
    data: upper.map((u, i) =>
      u === null || lower[i] === null ? null : u - (lower[i] as number),
    ),
    stack,
    lineStyle: { opacity: 0 },
    areaStyle: { color, opacity: 0.16 },
    showSymbol: false,
    silent: true,
    tooltip: { show: false },
  },
];

const markToday = (p: Palette, index: number) => ({
  symbol: 'none',
  silent: true,
  lineStyle: { color: p.ink.muted, type: 'dashed' },
  label: { color: p.ink.secondary, formatter: 'Today', position: 'end' },
  data: [{ xAxis: index }],
});

/**
 * Demand outlook: forecast (+80% range) vs the same weeks last year.
 * SKU errors are not perfectly correlated, so the aggregate range is
 * forecast ± sqrt(sum of squared SKU half-widths), not the sum of SKU bounds.
 */
export function outlookOption(p: Palette, rows: OutlookRow[]) {
  const weeks = [...new Set(rows.map((r) => r.week_start))].sort();
  const sum = (w: string, k: keyof OutlookRow) =>
    rows
      .filter((r) => r.week_start === w)
      .reduce((a, r) => a + Number(r[k] || 0), 0);
  const fc = weeks.map((w) => Math.round(sum(w, 'forecast_units')));
  const half = weeks.map((w) => Math.sqrt(sum(w, 'halfwidth_sq')));
  const lo = fc.map((f, i) => Math.max(0, Math.round(f - half[i])));
  const hi = fc.map((f, i) => Math.round(f + half[i]));
  const ly = weeks.map((w) => Math.round(sum(w, 'last_year_units')));
  return {
    ...base(p),
    legend: {
      ...base(p).legend,
      data: ['Same weeks last year', 'Forecast'],
    },
    tooltip: {
      ...base(p).tooltip,
      valueFormatter: (v: number) => `${num(v)} units`,
    },
    xAxis: weekAxis(p, weeks),
    yAxis: valueAxis(p, (v) => num(v)),
    series: [
      ...band(lo, hi, p.series.forecast, 'outlook-band'),
      line('Same weeks last year', ly, p.series.actual),
      line('Forecast', fc, p.series.forecast),
    ],
  };
}

/** Inbound supply by expected arrival week, stacked by pipeline stage (£). */
export function inboundOption(p: Palette, rows: InboundWeek[]) {
  const weeks = [...new Set(rows.map((r) => r.week_start))].sort();
  const val = (w: string, stage: string) =>
    rows.find((r) => r.week_start === w && r.stage === stage)?.value_gbp || 0;
  const bar = (stage: string, color: string, top: boolean) => ({
    name: stage,
    type: 'bar',
    stack: 'stage',
    data: weeks.map((w) => Math.round(val(w, stage))),
    barMaxWidth: 28,
    itemStyle: {
      color,
      borderColor: p.ink.surface,
      borderWidth: 1, // surface gap between stacked segments
      borderRadius: top ? [4, 4, 0, 0] : 0,
    },
  });
  return {
    ...base(p),
    tooltip: {
      ...base(p).tooltip,
      axisPointer: { type: 'shadow' },
      valueFormatter: (v: number) => gbp(v),
    },
    xAxis: weekAxis(p, weeks, true),
    yAxis: valueAxis(p, (v) => gbp(v, true)),
    series: [
      bar('In transit', p.pipeline.inTransit, false),
      bar('On order', p.pipeline.onOrder, true),
    ],
  };
}

/** Weeks of supply (on hand + in transit + on order) by product group — one series, no legend. */
export function coverOption(
  p: Palette,
  rows: GroupRow[],
  leadTimeWeeks: number,
) {
  const sorted = [...rows].sort((a, b) => a.weeks_of_cover - b.weeks_of_cover);
  return {
    ...base(p),
    legend: { show: false },
    grid: { left: 160, right: 56, top: 28, bottom: 28, containLabel: false },
    tooltip: {
      ...base(p).tooltip,
      trigger: 'item',
      formatter: (x: any) =>
        `${x.name}<br/><b>${num(x.value, 1)}</b> weeks of supply`,
    },
    xAxis: valueAxis(p, (v) => `${v}w`),
    yAxis: {
      type: 'category',
      data: sorted.map((r) => r.product_group),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: p.ink.secondary },
    },
    series: [
      {
        name: 'Weeks of supply',
        type: 'bar',
        data: sorted.map((r) => r.weeks_of_cover),
        barMaxWidth: 18,
        itemStyle: { color: p.series.actual, borderRadius: [0, 4, 4, 0] },
        label: {
          show: true,
          position: 'right',
          color: p.ink.secondary,
          formatter: (x: any) => `${num(x.value, 1)}w`,
        },
        markLine: {
          symbol: 'none',
          silent: true,
          lineStyle: { color: p.ink.muted, type: 'dashed' },
          label: {
            color: p.ink.secondary,
            position: 'end',
            formatter: `Lead time ~${num(leadTimeWeeks, 0)}w`,
          },
          data: [{ xAxis: leadTimeWeeks }],
        },
      },
    ],
  };
}

/** SKU demand: last 78 weeks actual + 26-week forecast with 80% range. */
export function skuDemandOption(p: Palette, d: SkuDetail) {
  const weeks = [
    ...d.history.map((h) => h.week_start),
    ...d.forecast.map((f) => f.week_start),
  ];
  const nH = d.history.length;
  const pad = (n: number) => Array(n).fill(null);
  const actual = [...d.history.map((h) => h.units), ...pad(d.forecast.length)];
  // forecast line starts at the last actual so the two read as one continuous story
  const fc = [
    ...pad(nH - 1),
    d.history[nH - 1]?.units ?? null,
    ...d.forecast.map((f) => f.forecast_units),
  ];
  const lo = [...pad(nH), ...d.forecast.map((f) => f.lower_80_units)];
  const hi = [...pad(nH), ...d.forecast.map((f) => f.upper_80_units)];
  return {
    ...base(p),
    legend: { ...base(p).legend, data: ['Actual demand', 'Forecast'] },
    tooltip: {
      ...base(p).tooltip,
      valueFormatter: (v: number) => (v === null ? '—' : `${num(v)} units`),
    },
    xAxis: weekAxis(p, weeks),
    yAxis: valueAxis(p, (v) => num(v)),
    series: [
      ...band(lo, hi, p.series.forecast, 'sku-band'),
      line('Actual demand', actual, p.series.actual),
      line('Forecast', fc, p.series.forecast, {
        markLine: markToday(p, nH - 1),
      }),
    ],
  };
}

/**
 * SKU projected stock (units), floored at zero; unmet demand shows as the
 * shaded stockout window and in the tooltip. A second line adds the
 * recommended order at its earliest arrival, so the fix is visible.
 */
export function skuStockOption(p: Palette, d: SkuDetail) {
  const weeks = d.projection.map((x) => x.week_start);
  const closing = d.projection.map((x) => x.closing_units);
  const rec = d.recommendation;
  let withOrder: number[] | null = null;
  if (rec && weeks.length) {
    const earliest = new Date(`${weeks[0]}T00:00:00`);
    earliest.setDate(earliest.getDate() + rec.lead_time_days);
    const need = new Date(`${rec.need_by_date.slice(0, 10)}T00:00:00`);
    const arrival = earliest > need ? earliest : need;
    let idx = weeks.findIndex(
      (w) =>
        new Date(`${w}T00:00:00`).getTime() + 6 * 864e5 >= arrival.getTime(),
    );
    if (idx < 0) idx = weeks.length;
    withOrder = closing.map((c, i) => (i >= idx ? c + rec.recommended_qty : c));
  }
  const firstOut = closing.findIndex((c) => c < 0);
  const lastOut =
    firstOut < 0 ? -1 : closing.map((c) => c < 0).lastIndexOf(true);
  const floor = (arr: number[]) => arr.map((v) => Math.max(0, v));
  const names = [
    'Projected stock',
    ...(withOrder ? ['With recommended order'] : []),
    'Inbound deliveries',
    'Safety stock',
  ];
  return {
    ...base(p),
    legend: { ...base(p).legend, data: names },
    tooltip: {
      ...base(p).tooltip,
      formatter: (items: any[]) => {
        const i = items[0]?.dataIndex ?? 0;
        const rows = items
          .filter((it) => it.value !== null && it.value !== undefined)
          .map((it) => `${it.marker}${it.seriesName}: <b>${num(it.value)}</b>`);
        const short =
          closing[i] < 0
            ? `<br/><span style="color:${STATUS.critical}">Shortfall: ${num(-closing[i])} units</span>`
            : '';
        return `${items[0]?.axisValueLabel}<br/>${rows.join('<br/>')}${short}`;
      },
    },
    xAxis: weekAxis(p, weeks, true),
    yAxis: valueAxis(p, (v) => num(v)),
    series: [
      {
        name: 'Inbound deliveries',
        type: 'bar',
        data: d.projection.map((x) =>
          x.inbound_units > 0 ? x.inbound_units : null,
        ),
        barMaxWidth: 18,
        itemStyle: { color: p.series.inbound, borderRadius: [4, 4, 0, 0] },
      },
      line('Projected stock', floor(closing), p.series.stock, {
        markArea:
          firstOut >= 0
            ? {
                silent: true,
                itemStyle: { color: STATUS.critical, opacity: 0.08 },
                label: {
                  color: STATUS.critical,
                  formatter: 'Stockout',
                  position: 'insideTop',
                },
                data: [
                  [
                    { xAxis: weekLabel(weeks[firstOut]) },
                    { xAxis: weekLabel(weeks[lastOut]) },
                  ],
                ],
              }
            : undefined,
      }),
      ...(withOrder
        ? [
            line('With recommended order', floor(withOrder), p.series.stock, {
              lineStyle: { width: 2, color: p.series.stock, type: [6, 4] },
            }),
          ]
        : []),
      line(
        'Safety stock',
        d.projection.map((x) => x.safety_stock_units),
        p.ink.muted,
        {
          lineStyle: { width: 2, color: p.ink.muted, type: 'dashed' },
        },
      ),
    ],
  };
}
