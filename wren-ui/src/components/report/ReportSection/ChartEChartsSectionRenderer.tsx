import { useMemo, useRef } from 'react';
import dynamic from 'next/dynamic';
import { Empty } from 'antd';
import ReactEchartsType from 'echarts-for-react';
import AntDesignSmartChart from '@/components/charts/AntDesignSmartChart';
import { echartsToSmartChart } from '@/components/charts/echartsToSmartChart';
import { ChartEChartsSectionConfig, ReportData } from '../types';

// Fallback for ECharts specs the adapter can't map (pie, scatter, dataset).
const ReactEcharts = dynamic(() => import('echarts-for-react'), {
  ssr: false,
}) as any;

interface Props {
  config: ChartEChartsSectionConfig;
  reportData: ReportData;
  echartsRef?: React.MutableRefObject<ReactEchartsType | null>;
}

export default function ChartEChartsSectionRenderer({
  config,
  reportData,
  echartsRef,
}: Props) {
  const fallbackRef = useRef<ReactEchartsType | null>(null);
  const ref = echartsRef || fallbackRef;

  const adapted = useMemo(
    () => echartsToSmartChart(reportData.echartsOption),
    [reportData.echartsOption],
  );

  if (!reportData.echartsOption) {
    return (
      <Empty
        description="No chart available. Generate a chart from the Chart tab first."
        style={{ padding: '24px 0' }}
      />
    );
  }

  // Preferred path: render via Ant Design Plots after adapting the spec.
  if (adapted) {
    return (
      <div data-report-chart="antdesign" style={{ height: config.height }}>
        <AntDesignSmartChart
          rows={adapted.rows}
          xAxis={adapted.xAxis}
          yAxis={adapted.yAxis}
          style={adapted.style}
          height={config.height}
        />
      </div>
    );
  }

  // Fallback: render the raw ECharts option for chart shapes the adapter
  // doesn't cover yet. The PDF export path (usePdfChartSvg) also still uses
  // ECharts, so keeping it around here doesn't cost us extra bundle.
  return (
    <div data-report-chart="echarts" style={{ height: config.height }}>
      <ReactEcharts
        ref={ref as any}
        option={reportData.echartsOption}
        style={{ height: config.height, width: '100%' }}
        theme={config.theme || 'light'}
        opts={{ renderer: 'canvas' }}
        notMerge
      />
    </div>
  );
}
