import { useMemo } from 'react';
import { Empty } from 'antd';
import AntDesignSmartChart from '@/components/charts/AntDesignSmartChart';
import type { VisxStyle } from '@/components/charts/smartChartTypes';
import { ChartVisxSectionConfig, ReportData } from '../types';

interface Props {
  config: ChartVisxSectionConfig;
  reportData: ReportData;
}

export default function ChartVisxSectionRenderer({
  config,
  reportData,
}: Props) {
  const { rowsAsObjects, columns } = reportData;

  const columnNames = useMemo(() => columns.map((c) => c.name), [columns]);

  const xAxis = config.xAxis || columnNames[0] || '';
  const yAxis = config.yAxis || columnNames.find((c) => c !== xAxis) || '';

  if (!rowsAsObjects.length) {
    return (
      <Empty
        description="No data available for chart."
        style={{ padding: '24px 0' }}
      />
    );
  }

  return (
    <div data-report-chart="antdesign" style={{ height: config.height }}>
      <AntDesignSmartChart
        rows={rowsAsObjects}
        xAxis={xAxis}
        yAxis={yAxis}
        seriesField={config.seriesField}
        aggregation={config.aggregation ?? 'sum'}
        color={config.color}
        style={(config.defaultStyle || 'BAR') as VisxStyle}
        geoMapping={undefined}
        height={config.height}
      />
    </div>
  );
}
