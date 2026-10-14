export type VisxStyle = "BAR" | "LINE" | "AREA" | "GEO_POINT" | "CHOROPLETH";

export type DataRow = Record<string, string | number | null>;

export type GeoMappingEntry = {
  source: string;
  target: string;
  confidence: number;
};

export type GeoMappingMetadata = {
  source_field?: string;
  target_key_type?: "country_name" | "iso_a2" | "iso_a3";
  mappings: GeoMappingEntry[];
  unresolved: string[];
};

export type DatasetOption = {
  id: string;
  label: string;
  description: string;
  rows: DataRow[];
  defaultX: string;
  defaultY: string;
  styleSuggestions: VisxStyle[];
};

export type NewChartRequest = {
  question: string;
  style: VisxStyle;
  xAxis: string;
  yAxis: string;
  rows: DataRow[];
};

export type NewChartResult = {
  reasoning: string;
  chart_type: VisxStyle;
  chart_schema: {
    xAxis: string;
    yAxis: string;
    style: VisxStyle;
    __geoMapping?: GeoMappingMetadata;
  };
};
