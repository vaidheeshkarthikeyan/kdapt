# NewChartApp

Standalone sample app demonstrating a **NewCharts-style interface** and **visx rendering pipeline** (bar/line/area + geo point + choropleth).

This app is intentionally separate from `wren-ui` and uses generated sample data.

## What this demonstrates

1. **Request interface** similar to NewCharts generation input.
2. **Response interface** carrying chart schema and optional `__geoMapping` metadata.
3. **Renderer switch logic** for visx styles.
4. **Geo behavior**:
   - GEO_POINT using longitude/latitude
   - CHOROPLETH using region/city labels normalized into ISO-A3 via mapping metadata

## Project location

`c:/KDAPT/NewCharts/NewChartApp`

## Run locally

```bash
npm install
npm run dev
```

Open: `http://localhost:5173`

## Build

```bash
npm run build
npm run preview
```

Preview runs at: `http://localhost:4173`

## Docker build/run (Windows Docker Desktop friendly)

```bash
docker build -t newchartapp:local .
docker run --rm -p 4173:4173 newchartapp:local
```

## Interface contracts in this sample

### Request (`NewChartRequest`)

```ts
{
  question: string;
  style: "BAR" | "LINE" | "AREA" | "GEO_POINT" | "CHOROPLETH";
  xAxis: string;
  yAxis: string;
  rows: Array<Record<string, string | number | null>>;
}
```

### Response (`NewChartResult`)

```ts
{
  reasoning: string;
  chart_type: VisxStyle;
  chart_schema: {
    style: VisxStyle;
    xAxis: string;
    yAxis: string;
    __geoMapping?: {
      source_field?: string;
      target_key_type?: 'country_name' | 'iso_a2' | 'iso_a3';
      mappings: Array<{ source: string; target: string; confidence: number }>;
      unresolved: string[];
    };
  };
}
```

## Real API wiring option

By default, app uses local mock API logic (`src/mockNewChartsApi.ts`).

To try calling a real NewCharts endpoint, set:

```bash
VITE_NEWCHARTS_API_BASE_URL=http://localhost:5555
```

Then `src/newChartsClient.ts` posts to:

`POST /v1/new-charts`

If unset, it falls back to mock mode.

## Recommended demo flow

1. Select dataset: **City + Region Revenue (Needs Mapping)**
2. Set style: **CHOROPLETH**
3. Click **Generate New Chart (Mock API)**
4. Inspect generated response panel; note `__geoMapping`
5. Observe choropleth render now maps city/region labels into country ISO-A3 keys
