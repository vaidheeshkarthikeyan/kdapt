import { useMemo, useState } from "react";
import VisxSmartChart from "./VisxSmartChart";
import { inferGeoMapping } from "./mockNewChartsApi";
import { DATASETS } from "./sampleData";
import { generateNewChart } from "./newChartsClient";
import { NewChartResult, VisxStyle } from "./types";

const VISX_STYLE_OPTIONS: VisxStyle[] = [
  "BAR",
  "LINE",
  "AREA",
  "GEO_POINT",
  "CHOROPLETH",
];

export default function App() {
  const [datasetId, setDatasetId] = useState(DATASETS[0].id);
  const selectedDataset = useMemo(
    () => DATASETS.find((item) => item.id === datasetId) || DATASETS[0],
    [datasetId],
  );

  const columns = useMemo(
    () => Object.keys(selectedDataset.rows[0] || {}),
    [selectedDataset],
  );

  const [style, setStyle] = useState<VisxStyle>(
    selectedDataset.styleSuggestions[0],
  );
  const [xAxis, setXAxis] = useState(selectedDataset.defaultX);
  const [yAxis, setYAxis] = useState(selectedDataset.defaultY);
  const [question, setQuestion] = useState(
    "Show me the best chart for this dataset and include geo normalization if needed.",
  );
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<NewChartResult | null>(null);

  const activeStyle = result?.chart_schema.style || style;
  const activeXAxis = result?.chart_schema.xAxis || xAxis;
  const activeYAxis = result?.chart_schema.yAxis || yAxis;
  const activeGeoMapping = useMemo(() => {
    if (result?.chart_schema.__geoMapping) {
      return result.chart_schema.__geoMapping;
    }

    if (activeStyle === "CHOROPLETH") {
      return inferGeoMapping(
        selectedDataset.rows as Record<string, unknown>[],
        activeXAxis,
      );
    }

    return undefined;
  }, [result, activeStyle, activeXAxis, selectedDataset.rows]);

  const onDatasetChange = (id: string) => {
    const dataset = DATASETS.find((item) => item.id === id);
    if (!dataset) return;

    setDatasetId(dataset.id);
    setStyle(dataset.styleSuggestions[0]);
    setXAxis(dataset.defaultX);
    setYAxis(dataset.defaultY);
    setResult(null);
  };

  const onGenerate = async () => {
    setLoading(true);
    try {
      const response = await generateNewChart({
        question,
        rows: selectedDataset.rows,
        style,
        xAxis,
        yAxis,
      });
      setResult(response);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="hero">
        <h1>NewChartApp</h1>
        <p>
          Standalone demo of a NewCharts-style interface + visx renderer with
          geo point and choropleth support.
        </p>
      </header>

      <main className="grid-layout">
        <section className="panel controls">
          <h2>NewCharts Request Builder</h2>

          <label className="field-label">Dataset</label>
          <select
            value={selectedDataset.id}
            onChange={(event) => onDatasetChange(event.target.value)}
          >
            {DATASETS.map((dataset) => (
              <option key={dataset.id} value={dataset.id}>
                {dataset.label}
              </option>
            ))}
          </select>
          <p className="field-help">{selectedDataset.description}</p>

          <label className="field-label">Style</label>
          <select
            value={style}
            onChange={(event) => setStyle(event.target.value as VisxStyle)}
          >
            {VISX_STYLE_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>

          <div className="two-col">
            <div>
              <label className="field-label">X Axis</label>
              <select
                value={xAxis}
                onChange={(event) => setXAxis(event.target.value)}
              >
                {columns.map((column) => (
                  <option key={column} value={column}>
                    {column}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="field-label">Y Axis</label>
              <select
                value={yAxis}
                onChange={(event) => setYAxis(event.target.value)}
              >
                {columns.map((column) => (
                  <option key={column} value={column}>
                    {column}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <label className="field-label">Question</label>
          <textarea
            rows={4}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
          />

          <button className="primary" onClick={onGenerate} disabled={loading}>
            {loading ? "Generating..." : "Generate New Chart (Mock API)"}
          </button>
        </section>

        <section className="panel chart-panel">
          <h2>visx Render Output</h2>
          <p className="field-help">
            Current render: <strong>{activeStyle}</strong> using{" "}
            <strong>{activeXAxis}</strong>
            {" / "}
            <strong>{activeYAxis}</strong>
          </p>

          <div className="chart-wrap">
            <VisxSmartChart
              rows={selectedDataset.rows}
              style={activeStyle}
              xAxis={activeXAxis}
              yAxis={activeYAxis}
              geoMapping={activeGeoMapping}
            />
          </div>

          <h3>Sample Preview Rows</h3>
          <pre className="json">
            {JSON.stringify(selectedDataset.rows.slice(0, 6), null, 2)}
          </pre>
        </section>

        <section className="panel response-panel">
          <h2>Interface Contracts</h2>
          <h3>Request</h3>
          <pre className="json">
            {JSON.stringify(
              {
                question,
                style,
                xAxis,
                yAxis,
                rowCount: selectedDataset.rows.length,
              },
              null,
              2,
            )}
          </pre>

          <h3>Mock NewCharts Response</h3>
          <pre className="json">{JSON.stringify(result, null, 2)}</pre>

          <div className="note-box">
            <strong>Tip:</strong> Choose the <em>City + Region Revenue</em>{" "}
            dataset and use
            <em> CHOROPLETH</em>. The mock API emits <code>__geoMapping</code>{" "}
            to normalize city/region labels into ISO-A3 keys.
          </div>
        </section>
      </main>
    </div>
  );
}
