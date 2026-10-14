import { generateNewChart as generateMockNewChart } from "./mockNewChartsApi";
import { NewChartRequest, NewChartResult } from "./types";

type WrenAiChartResponse = {
  data?: {
    reasoning?: string;
    chartType?: string;
    chartSchema?: Record<string, unknown>;
  };
};

const normalizeResult = (
  fallback: NewChartRequest,
  raw: WrenAiChartResponse,
): NewChartResult => {
  const chartSchema = raw.data?.chartSchema || {};
  return {
    reasoning: raw.data?.reasoning || "Response received from NewCharts API.",
    chart_type:
      (raw.data?.chartType as NewChartResult["chart_type"]) || fallback.style,
    chart_schema: {
      style: (fallback.style ||
        "BAR") as NewChartResult["chart_schema"]["style"],
      xAxis: fallback.xAxis,
      yAxis: fallback.yAxis,
      __geoMapping:
        chartSchema.__geoMapping as NewChartResult["chart_schema"]["__geoMapping"],
    },
  };
};

export const generateNewChart = async (
  request: NewChartRequest,
): Promise<NewChartResult> => {
  const apiBaseUrl = import.meta.env.VITE_NEWCHARTS_API_BASE_URL as
    | string
    | undefined;

  if (!apiBaseUrl) {
    return generateMockNewChart(request);
  }

  const response = await fetch(`${apiBaseUrl}/v1/new-charts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: request.question,
      sql: "SELECT * FROM sample_table",
      sample_data: request.rows,
    }),
  });

  if (!response.ok) {
    throw new Error(`NewCharts API failed with ${response.status}`);
  }

  const raw = (await response.json()) as WrenAiChartResponse;
  return normalizeResult(request, raw);
};
