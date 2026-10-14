import {
  GeoMappingEntry,
  GeoMappingMetadata,
  NewChartRequest,
  NewChartResult,
} from "./types";

const cityToIsoA3: Record<string, string> = {
  "new york": "USA",
  chicago: "USA",
  "los angeles": "USA",
  seattle: "USA",
  "san diego": "USA",
  toronto: "CAN",
  london: "GBR",
  tokyo: "JPN",
  sydney: "AUS",
};

const regionToIsoA3: Record<string, string> = {
  east: "USA",
  midwest: "USA",
  west: "USA",
  northwest: "USA",
  europe: "GBR",
  apac: "JPN",
  anz: "AUS",
};

const normalizeKey = (value: unknown) =>
  String(value ?? "")
    .trim()
    .toLowerCase();

export const inferGeoMapping = (
  rows: Record<string, unknown>[],
  xAxis: string,
) => {
  const uniqueLabels = Array.from(
    new Set(rows.map((row) => String(row[xAxis] ?? ""))),
  );

  const mappings: GeoMappingEntry[] = [];
  const unresolved: string[] = [];

  uniqueLabels.forEach((label) => {
    const normalized = normalizeKey(label);
    const mapped =
      cityToIsoA3[normalized] || regionToIsoA3[normalized] || label;

    if (mapped === label && mapped.length === 3) {
      mappings.push({
        source: label,
        target: mapped.toUpperCase(),
        confidence: 0.99,
      });
      return;
    }

    if (cityToIsoA3[normalized] || regionToIsoA3[normalized]) {
      mappings.push({ source: label, target: mapped, confidence: 0.88 });
      return;
    }

    unresolved.push(label);
  });

  const result: GeoMappingMetadata = {
    source_field: xAxis,
    target_key_type: "iso_a3",
    mappings,
    unresolved,
  };

  return result;
};

export const generateNewChart = async (
  request: NewChartRequest,
): Promise<NewChartResult> => {
  await new Promise((resolve) => setTimeout(resolve, 320));

  const result: NewChartResult = {
    reasoning:
      request.style === "CHOROPLETH"
        ? "Detected geographic labels and generated a normalization map into ISO-A3 for choropleth fill matching."
        : "Generated a visx-ready chart schema with selected X/Y fields.",
    chart_type: request.style,
    chart_schema: {
      style: request.style,
      xAxis: request.xAxis,
      yAxis: request.yAxis,
    },
  };

  if (request.style === "CHOROPLETH") {
    result.chart_schema.__geoMapping = inferGeoMapping(
      request.rows as Record<string, unknown>[],
      request.xAxis,
    );
  }

  return result;
};
