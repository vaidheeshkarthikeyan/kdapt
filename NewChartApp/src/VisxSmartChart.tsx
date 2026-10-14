import {
  useMemo,
  useState,
  type MouseEvent as ReactMouseEvent,
  type WheelEvent as ReactWheelEvent,
} from "react";
import { AxisBottom, AxisLeft } from "@visx/axis";
import { geoAlbersUsa, geoMercator, geoPath } from "d3-geo";
import { Group } from "@visx/group";
import { scaleBand, scaleLinear } from "@visx/scale";
import { AreaClosed, Bar, LinePath } from "@visx/shape";
import { feature } from "topojson-client";
import usStatesAtlas from "us-atlas/states-10m.json";
import worldAtlas from "world-atlas/countries-110m.json";
import { DataRow, GeoMappingMetadata, VisxStyle } from "./types";

type Props = {
  rows: DataRow[];
  xAxis: string;
  yAxis: string;
  style: VisxStyle;
  geoMapping?: GeoMappingMetadata;
  width?: number;
  height?: number;
};

const MARGIN = { top: 20, right: 20, bottom: 40, left: 56 };
const COLORS = {
  primary: "#0b6bcb",
  area: "rgba(11, 107, 203, 0.2)",
  point: "#cb3f0b",
  choroplethLow: "#e8f4ff",
};

const numberFormatter = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 0,
});

const MIN_ZOOM = 1;
const MAX_ZOOM = 8;

const compactNumberFormatter = new Intl.NumberFormat("en-US", {
  notation: "compact",
  maximumFractionDigits: 1,
});

const ISO_A3_TO_COUNTRY_NAME: Record<string, string> = {
  USA: "United States of America",
  CAN: "Canada",
  GBR: "United Kingdom",
  JPN: "Japan",
  AUS: "Australia",
  DEU: "Germany",
  FRA: "France",
  BRA: "Brazil",
  IND: "India",
};

const US_STATE_FIPS_TO_NAME: Record<string, string> = {
  "01": "Alabama",
  "02": "Alaska",
  "04": "Arizona",
  "05": "Arkansas",
  "06": "California",
  "08": "Colorado",
  "09": "Connecticut",
  "10": "Delaware",
  "11": "District of Columbia",
  "12": "Florida",
  "13": "Georgia",
  "15": "Hawaii",
  "16": "Idaho",
  "17": "Illinois",
  "18": "Indiana",
  "19": "Iowa",
  "20": "Kansas",
  "21": "Kentucky",
  "22": "Louisiana",
  "23": "Maine",
  "24": "Maryland",
  "25": "Massachusetts",
  "26": "Michigan",
  "27": "Minnesota",
  "28": "Mississippi",
  "29": "Missouri",
  "30": "Montana",
  "31": "Nebraska",
  "32": "Nevada",
  "33": "New Hampshire",
  "34": "New Jersey",
  "35": "New Mexico",
  "36": "New York",
  "37": "North Carolina",
  "38": "North Dakota",
  "39": "Ohio",
  "40": "Oklahoma",
  "41": "Oregon",
  "42": "Pennsylvania",
  "44": "Rhode Island",
  "45": "South Carolina",
  "46": "South Dakota",
  "47": "Tennessee",
  "48": "Texas",
  "49": "Utah",
  "50": "Vermont",
  "51": "Virginia",
  "53": "Washington",
  "54": "West Virginia",
  "55": "Wisconsin",
  "56": "Wyoming",
};

const toNumber = (value: unknown) => {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
};

const normalizeRegionKey = (value: unknown) =>
  String(value ?? "")
    .trim()
    .toLowerCase();

const canonicalizeRegionKey = (value: unknown) => {
  const normalized = normalizeRegionKey(value);
  if (normalized.length === 3) {
    const mappedName = ISO_A3_TO_COUNTRY_NAME[normalized.toUpperCase()];
    if (mappedName) return normalizeRegionKey(mappedName);
  }
  return normalized;
};

const getFeatureRegionKeys = (featureItem: any) => {
  const props = featureItem?.properties || {};
  const keys = [
    featureItem?.id,
    props?.name,
    props?.NAME,
    props?.admin,
    props?.ADMIN,
    props?.iso_a2,
    props?.ISO_A2,
    props?.iso_a3,
    props?.ISO_A3,
  ];

  return Array.from(
    new Set(
      keys
        .map((key) => normalizeRegionKey(key))
        .filter((key) => key.length > 0),
    ),
  );
};

const countryFeatures =
  ((feature(worldAtlas as any, (worldAtlas as any)?.objects?.countries) as any)
    ?.features as any[]) || [];

const usStateFeatures =
  ((
    feature(
      usStatesAtlas as any,
      (usStatesAtlas as any)?.objects?.states,
    ) as any
  )?.features as any[]) || [];

const hashString = (value: string) => {
  let hash = 0;
  for (let i = 0; i < value.length; i += 1) {
    hash = (hash << 5) - hash + value.charCodeAt(i);
    hash |= 0;
  }
  return Math.abs(hash);
};

export default function VisxSmartChart({
  rows,
  xAxis,
  yAxis,
  style,
  geoMapping,
  width = 980,
  height = 420,
}: Props) {
  const [zoomLevel, setZoomLevel] = useState(1);
  const [panOffset, setPanOffset] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number } | null>(
    null,
  );
  const [hoveredRegion, setHoveredRegion] = useState<{
    country: string;
    value: number;
  } | null>(null);
  const [selectedRegion, setSelectedRegion] = useState<{
    country: string;
    value: number;
  } | null>(null);
  const [valueDisplayMode, setValueDisplayMode] = useState<"full" | "compact">(
    "full",
  );

  const formatMetricValue = (value: number) => {
    return valueDisplayMode === "compact"
      ? compactNumberFormatter.format(value)
      : numberFormatter.format(value);
  };

  const innerWidth = width - MARGIN.left - MARGIN.right;
  const innerHeight = height - MARGIN.top - MARGIN.bottom;

  const categories = useMemo(
    () => rows.map((row) => String(row[xAxis] ?? "")),
    [rows, xAxis],
  );

  const numericValues = useMemo(
    () => rows.map((row) => toNumber(row[yAxis])),
    [rows, yAxis],
  );

  const maxValue = useMemo(
    () => Math.max(0, ...numericValues),
    [numericValues],
  );

  const xScale = useMemo(
    () =>
      scaleBand<string>({
        domain: categories,
        range: [0, innerWidth],
        padding: 0.2,
      }),
    [categories, innerWidth],
  );

  const yScale = useMemo(
    () =>
      scaleLinear<number>({
        domain: [0, maxValue || 1],
        range: [innerHeight, 0],
        nice: true,
      }),
    [maxValue, innerHeight],
  );

  const projection = useMemo(
    () =>
      geoMercator()
        .fitSize([innerWidth, innerHeight], {
          type: "FeatureCollection",
          features: countryFeatures,
        } as any)
        .precision(0.1),
    [innerWidth, innerHeight],
  );

  const pathGenerator = useMemo(() => geoPath(projection), [projection]);

  const usProjection = useMemo(
    () =>
      geoAlbersUsa().fitSize([420, 250], {
        type: "FeatureCollection",
        features: usStateFeatures,
      } as any),
    [],
  );

  const usPathGenerator = useMemo(() => geoPath(usProjection), [usProjection]);

  const usStateValueByFips = useMemo(() => {
    const selectedCountry = normalizeRegionKey(selectedRegion?.country || "");
    const isUnitedStates = selectedCountry.includes("united states");
    if (!isUnitedStates || !selectedRegion || selectedRegion.value <= 0) {
      return {} as Record<string, number>;
    }

    const entries = Object.entries(US_STATE_FIPS_TO_NAME);
    const weighted = entries.map(([fips, stateName]) => {
      const weight = (hashString(stateName) % 100) + 25;
      return { fips, weight };
    });

    const totalWeight = weighted.reduce((sum, entry) => sum + entry.weight, 0);
    return weighted.reduce(
      (acc, entry) => {
        acc[entry.fips] = (selectedRegion.value * entry.weight) / totalWeight;
        return acc;
      },
      {} as Record<string, number>,
    );
  }, [selectedRegion]);

  const usStateMaxValue = useMemo(
    () =>
      Math.max(
        0,
        ...Object.values(usStateValueByFips).map((value) => toNumber(value)),
      ),
    [usStateValueByFips],
  );

  if (!rows.length || !xAxis || !yAxis) {
    return (
      <div className="empty-state">No data available to render this chart.</div>
    );
  }

  if (style === "GEO_POINT") {
    return (
      <svg width={width} height={height}>
        <Group left={MARGIN.left} top={MARGIN.top}>
          {countryFeatures.map((featureItem, index) => (
            <path
              key={`${featureItem?.id || index}`}
              d={pathGenerator(featureItem) || ""}
              fill="#f8fafc"
              stroke="#d0d7de"
              strokeWidth={0.7}
            />
          ))}
          {rows.map((row, index) => {
            const lng = toNumber(row[xAxis]);
            const lat = toNumber(row[yAxis]);
            const point = projection([lng, lat]);
            if (!point) return null;
            return (
              <circle
                key={`point-${index}`}
                cx={point[0]}
                cy={point[1]}
                r={4}
                fill={COLORS.point}
                fillOpacity={0.8}
              />
            );
          })}
        </Group>
      </svg>
    );
  }

  if (style === "CHOROPLETH") {
    const clampPan = (nextX: number, nextY: number, nextZoom: number) => {
      const maxPanX = (innerWidth * nextZoom - innerWidth) / 2;
      const maxPanY = (innerHeight * nextZoom - innerHeight) / 2;
      return {
        x: Math.min(Math.max(nextX, -maxPanX), maxPanX),
        y: Math.min(Math.max(nextY, -maxPanY), maxPanY),
      };
    };

    const mappedRegionLookup = (geoMapping?.mappings || []).reduce(
      (acc, mapping) => {
        const sourceKey = normalizeRegionKey(mapping.source);
        const targetKey = normalizeRegionKey(mapping.target);
        if (!sourceKey || !targetKey) return acc;
        acc[sourceKey] = targetKey;
        return acc;
      },
      {} as Record<string, string>,
    );

    const byRegion = rows.reduce<Record<string, number>>((acc, row) => {
      const source = normalizeRegionKey(row[xAxis]);
      const regionKey = canonicalizeRegionKey(
        mappedRegionLookup[source] || source,
      );
      if (!regionKey) return acc;
      acc[regionKey] = toNumber(row[yAxis]);
      return acc;
    }, {});

    const mappableKeys = new Set(
      countryFeatures.flatMap((featureItem) =>
        getFeatureRegionKeys(featureItem),
      ),
    );

    const matchedRegionCount = Object.keys(byRegion).filter((key) =>
      mappableKeys.has(key),
    ).length;

    if (matchedRegionCount === 0) {
      return (
        <div className="empty-state">
          Choropleth could not map region keys. Provide country names or ISO
          codes, or pass geoMapping metadata from NewCharts.
        </div>
      );
    }

    const maxRegionValue = Math.max(
      0,
      ...Object.values(byRegion).map((value) => toNumber(value)),
    );
    const baseTranslateX = (innerWidth - innerWidth * zoomLevel) / 2;
    const baseTranslateY = (innerHeight - innerHeight * zoomLevel) / 2;
    const zoomTranslateX = (baseTranslateX + panOffset.x).toFixed(2);
    const zoomTranslateY = (baseTranslateY + panOffset.y).toFixed(2);

    const renderedRegions = countryFeatures.map((featureItem, index) => {
      const featureKeys = getFeatureRegionKeys(featureItem);
      const matchedFeatureKey = featureKeys.find((key) => key in byRegion);
      const regionValue = matchedFeatureKey
        ? toNumber(byRegion[matchedFeatureKey])
        : 0;
      const intensity =
        maxRegionValue > 0 ? Math.min(regionValue / maxRegionValue, 1) : 0;
      const fill =
        intensity === 0
          ? COLORS.choroplethLow
          : `rgba(11, 107, 203, ${0.2 + intensity * 0.8})`;

      const centroid = pathGenerator.centroid(featureItem);
      const cx = Number.isFinite(centroid[0]) ? centroid[0] : 0;
      const cy = Number.isFinite(centroid[1]) ? centroid[1] : 0;
      const countryName = String(
        featureItem?.properties?.name ||
          featureItem?.properties?.admin ||
          featureItem?.id ||
          `Region ${index}`,
      );

      return {
        featureItem,
        index,
        fill,
        regionValue,
        countryName,
        cx,
        cy,
      };
    });

    const labelRegions = renderedRegions.filter(
      (region) => region.regionValue > 0 && zoomLevel >= 1.4,
    );

    const printedAt = new Date().toLocaleString();

    const onZoomIn = () => {
      const nextZoom = Math.min(zoomLevel + 0.35, MAX_ZOOM);
      setZoomLevel(nextZoom);
      setPanOffset((current) => clampPan(current.x, current.y, nextZoom));
    };

    const onZoomOut = () => {
      const nextZoom = Math.max(zoomLevel - 0.35, MIN_ZOOM);
      setZoomLevel(nextZoom);
      setPanOffset((current) => clampPan(current.x, current.y, nextZoom));
    };

    const onResetZoom = () => {
      setZoomLevel(1);
      setPanOffset({ x: 0, y: 0 });
      setIsDragging(false);
      setDragStart(null);
    };

    const onWheelZoom = (event: ReactWheelEvent<SVGSVGElement>) => {
      event.preventDefault();
      const step = event.deltaY > 0 ? -0.2 : 0.2;
      const nextZoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, zoomLevel + step));
      if (nextZoom === zoomLevel) return;
      setZoomLevel(nextZoom);
      setPanOffset((current) => clampPan(current.x, current.y, nextZoom));
      if (nextZoom === MIN_ZOOM) {
        setIsDragging(false);
        setDragStart(null);
      }
    };

    const onMapMouseDown = (event: ReactMouseEvent<SVGSVGElement>) => {
      if (zoomLevel <= 1) return;
      setIsDragging(true);
      setDragStart({
        x: event.clientX - panOffset.x,
        y: event.clientY - panOffset.y,
      });
    };

    const onMapMouseMove = (event: ReactMouseEvent<SVGSVGElement>) => {
      if (!isDragging || !dragStart) return;
      const nextX = event.clientX - dragStart.x;
      const nextY = event.clientY - dragStart.y;
      setPanOffset(clampPan(nextX, nextY, zoomLevel));
    };

    const stopDrag = () => {
      setIsDragging(false);
      setDragStart(null);
    };

    const onPrintMap = () => {
      if (typeof window !== "undefined") {
        window.print();
      }
    };

    return (
      <div className="map-shell">
        <div className="map-print-header">
          <h2>NewChartApp - Choropleth Map</h2>
          <div className="map-print-meta">
            <span>Style: {style}</span>
            <span>X: {xAxis}</span>
            <span>Y: {yAxis}</span>
            <span>Printed: {printedAt}</span>
          </div>
        </div>

        <div className="map-toolbar">
          <button type="button" onClick={onZoomOut}>
            -
          </button>
          <button type="button" onClick={onZoomIn}>
            +
          </button>
          <button type="button" onClick={onResetZoom}>
            Reset
          </button>
          <button type="button" onClick={onPrintMap} className="map-print-btn">
            Print Map
          </button>
          <span className="map-zoom-indicator">
            Zoom {zoomLevel.toFixed(1)}x
          </span>
        </div>

        <div className="map-legend-row">
          <div className="map-legend">
            <span>Low</span>
            <div className="map-legend-gradient" />
            <span>High</span>
            <span className="map-legend-max">
              Max: {formatMetricValue(maxRegionValue)}
            </span>
          </div>

          <div className="map-format-toggle">
            <button
              type="button"
              className={valueDisplayMode === "full" ? "active" : ""}
              onClick={() => setValueDisplayMode("full")}
            >
              Full
            </button>
            <button
              type="button"
              className={valueDisplayMode === "compact" ? "active" : ""}
              onClick={() => setValueDisplayMode("compact")}
            >
              Compact
            </button>
          </div>
        </div>

        <svg
          width={width}
          height={height}
          className="map-canvas"
          style={{
            cursor:
              zoomLevel > 1 ? (isDragging ? "grabbing" : "grab") : "default",
          }}
          onWheel={onWheelZoom}
          onMouseDown={onMapMouseDown}
          onMouseMove={onMapMouseMove}
          onMouseUp={stopDrag}
          onMouseLeave={() => {
            setHoveredRegion(null);
            stopDrag();
          }}
        >
          <Group left={MARGIN.left} top={MARGIN.top}>
            <Group
              transform={`translate(${zoomTranslateX}, ${zoomTranslateY}) scale(${zoomLevel})`}
            >
              {renderedRegions.map((region) => (
                <path
                  key={`${region.featureItem?.id || region.index}`}
                  d={pathGenerator(region.featureItem) || ""}
                  fill={region.fill}
                  stroke="#d0d7de"
                  strokeWidth={0.7}
                  onMouseEnter={() =>
                    setHoveredRegion({
                      country: region.countryName,
                      value: region.regionValue,
                    })
                  }
                  onClick={() =>
                    setSelectedRegion({
                      country: region.countryName,
                      value: region.regionValue,
                    })
                  }
                />
              ))}

              {labelRegions.map((region) => (
                <g
                  key={`label-${region.featureItem?.id || region.index}`}
                  transform={`translate(${region.cx}, ${region.cy})`}
                  pointerEvents="none"
                >
                  <text
                    className="map-label-country"
                    textAnchor="middle"
                    dy="-0.25em"
                  >
                    {region.countryName}
                  </text>
                  <text
                    className="map-label-value"
                    textAnchor="middle"
                    dy="0.95em"
                  >
                    {formatMetricValue(region.regionValue)}
                  </text>
                </g>
              ))}
            </Group>
          </Group>
        </svg>

        <div className="map-tooltip">
          {hoveredRegion ? (
            <>
              <strong>{hoveredRegion.country}</strong>
              <span>Value: {formatMetricValue(hoveredRegion.value)}</span>
            </>
          ) : (
            <span>Hover a country to see its value.</span>
          )}
        </div>

        <div className="map-selected-panel">
          {selectedRegion ? (
            <>
              <div className="map-selected-header">
                <strong>Pinned region</strong>
                <button type="button" onClick={() => setSelectedRegion(null)}>
                  Clear
                </button>
              </div>
              <div className="map-selected-content">
                <span>{selectedRegion.country}</span>
                <span>{formatMetricValue(selectedRegion.value)}</span>
              </div>
            </>
          ) : (
            <span>
              Click a country on the map to pin its value for comparison.
            </span>
          )}
        </div>

        {Object.keys(usStateValueByFips).length > 0 && (
          <div className="us-drilldown-panel">
            <div className="us-drilldown-header">
              <strong>US State Drilldown</strong>
              <span>Synthetic split for demo only</span>
            </div>

            <svg width={420} height={250} className="us-drilldown-map">
              {usStateFeatures.map((stateFeature, index) => {
                const fipsCode = String(stateFeature?.id ?? "").padStart(
                  2,
                  "0",
                );
                const stateName =
                  US_STATE_FIPS_TO_NAME[fipsCode] || `State ${fipsCode}`;
                const stateValue = toNumber(usStateValueByFips[fipsCode]);
                const intensity =
                  usStateMaxValue > 0
                    ? Math.min(stateValue / usStateMaxValue, 1)
                    : 0;
                const fill =
                  intensity === 0
                    ? "#eef3f8"
                    : `rgba(11, 107, 203, ${0.2 + intensity * 0.8})`;

                return (
                  <path
                    key={`us-state-${stateFeature?.id || index}`}
                    d={usPathGenerator(stateFeature) || ""}
                    fill={fill}
                    stroke="#a8bacd"
                    strokeWidth={0.8}
                  >
                    <title>
                      {stateName}: {formatMetricValue(stateValue)}
                    </title>
                  </path>
                );
              })}
            </svg>
          </div>
        )}
      </div>
    );
  }

  return (
    <svg width={width} height={height}>
      <Group left={MARGIN.left} top={MARGIN.top}>
        {style === "BAR" &&
          rows.map((row, index) => {
            const x = xScale(String(row[xAxis] ?? ""));
            const y = yScale(toNumber(row[yAxis]));
            if (x === undefined) return null;

            return (
              <Bar
                key={`bar-${index}`}
                x={x}
                y={y}
                width={xScale.bandwidth()}
                height={innerHeight - y}
                fill={COLORS.primary}
                rx={2}
              />
            );
          })}

        {style === "LINE" && (
          <LinePath
            data={rows}
            x={(row: DataRow) =>
              (xScale(String(row[xAxis] ?? "")) || 0) + xScale.bandwidth() / 2
            }
            y={(row: DataRow) => yScale(toNumber(row[yAxis]))}
            stroke={COLORS.primary}
            strokeWidth={2}
            curve={null as any}
          />
        )}

        {style === "AREA" && (
          <AreaClosed
            data={rows}
            x={(row: DataRow) =>
              (xScale(String(row[xAxis] ?? "")) || 0) + xScale.bandwidth() / 2
            }
            y={(row: DataRow) => yScale(toNumber(row[yAxis]))}
            yScale={yScale}
            stroke={COLORS.primary}
            fill={COLORS.area}
          />
        )}

        <AxisLeft
          scale={yScale}
          stroke="#7f8a96"
          tickStroke="#7f8a96"
          tickLabelProps={() => ({
            fill: "#44505c",
            fontSize: 10,
            textAnchor: "end",
            dy: "0.33em",
            dx: "-0.25em",
          })}
        />

        <AxisBottom
          top={innerHeight}
          scale={xScale}
          stroke="#7f8a96"
          tickStroke="#7f8a96"
          tickLabelProps={() => ({
            fill: "#44505c",
            fontSize: 10,
            textAnchor: "middle",
            dy: "0.8em",
          })}
        />
      </Group>
    </svg>
  );
}
