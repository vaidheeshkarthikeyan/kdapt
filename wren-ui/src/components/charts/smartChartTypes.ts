// Shared chart style + geo-mapping type definitions used by AntDesignSmartChart
// and its call sites. These used to live inside VisxSmartChart.tsx; moved here
// so Visx can be deleted without breaking other imports.

export type SmartChartStyle =
  | 'BAR'
  | 'BAR_HORIZONTAL'
  | 'BAR_GROUPED'
  | 'BAR_STACKED'
  | 'LINE'
  | 'LINE_GROUPED'
  | 'AREA'
  | 'PIE'
  | 'DONUT'
  | 'SCATTER'
  | 'GEO_POINT'
  | 'CHOROPLETH';

// Used by the chart toolbar's "Aggregation" picker and by the
// AntDesignSmartChart pre-aggregation pipeline. Mirrors the pivot-table
// aggregation enum so the LLM (and the user) doesn't have to learn two.
export type SmartChartAggregation =
  | 'sum'
  | 'avg'
  | 'min'
  | 'max'
  | 'count'
  | 'countDistinct';

export type GeoMappingEntry = {
  source?: string;
  target?: string;
  confidence?: number;
};

export type GeoMappingMetadata = {
  source_field?: string;
  target_key_type?: 'country_name' | 'iso_a2' | 'iso_a3';
  mappings?: GeoMappingEntry[];
  unresolved?: string[];
};

// Alias kept for callsites that still import VisxStyle. Safe to drop once the
// last consumer is on SmartChartStyle.
export type VisxStyle = SmartChartStyle;
