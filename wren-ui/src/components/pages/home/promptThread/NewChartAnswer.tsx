import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert,
  Button,
  ColorPicker,
  Form,
  Input,
  Modal,
  Select,
  Skeleton,
  Space,
  message,
} from 'antd';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import { attachLoading } from '@/utils/helper';
import {
  Props as AnswerResultProps,
  ChartOverride,
} from '@/components/pages/home/promptThread/AnswerResult';
import { withModelSetParam } from '@/utils/auth';
import usePromptThreadStore, { useThreadAccess } from './store';
import { getIsChartFinished } from '@/components/pages/home/promptThread/ChartAnswer';
import {
  ChartType,
  DashboardItemType,
  ChartTaskStatus,
} from '@/apollo/client/graphql/__types__';
import { usePreviewDataMutation } from '@/apollo/client/graphql/home.generated';
import { useCreateDashboardItemMutation } from '@/apollo/client/graphql/dashboard.generated';
import AntDesignSmartChart from '@/components/charts/AntDesignSmartChart';
import type {
  GeoMappingMetadata,
  VisxStyle,
} from '@/components/charts/smartChartTypes';

type DataRow = Record<string, any>;
type GeocodePoint = { lat: number; lng: number };
type GeocodeCountry = {
  countryCode?: string;
  countryName?: string;
};

const VISX_STYLE_OPTIONS = [
  { label: 'Bar (vertical)', value: 'BAR' },
  { label: 'Bar (horizontal)', value: 'BAR_HORIZONTAL' },
  { label: 'Bar (grouped)', value: 'BAR_GROUPED' },
  { label: 'Bar (stacked)', value: 'BAR_STACKED' },
  { label: 'Line', value: 'LINE' },
  { label: 'Line (multi-series)', value: 'LINE_GROUPED' },
  { label: 'Area', value: 'AREA' },
  { label: 'Pie', value: 'PIE' },
  { label: 'Donut', value: 'DONUT' },
  { label: 'Scatter', value: 'SCATTER' },
  { label: 'Geo Point Map', value: 'GEO_POINT' },
  { label: 'Choropleth', value: 'CHOROPLETH' },
];

const SERIES_STYLES = new Set(['BAR_GROUPED', 'BAR_STACKED', 'LINE_GROUPED']);

const AGGREGATION_OPTIONS = [
  { label: 'Sum', value: 'sum' },
  { label: 'Average', value: 'avg' },
  { label: 'Min', value: 'min' },
  { label: 'Max', value: 'max' },
  { label: 'Count', value: 'count' },
  { label: 'Count (distinct)', value: 'countDistinct' },
];

const SMART_CHARTS_DEBUG_ENABLED =
  process.env.NEXT_PUBLIC_SMART_CHARTS_DEBUG === 'true';

const logSmartChartsDebug = (event: string, payload: Record<string, any>) => {
  if (!SMART_CHARTS_DEBUG_ENABLED || typeof window === 'undefined') return;
  console.debug(`[SmartCharts][UI] ${event}`, payload);
};

const isNumericField = (rows: DataRow[], field: string) => {
  return rows.some((row) => Number.isFinite(Number(row[field])));
};

const getNumericFields = (rows: DataRow[], columns: string[]) => {
  return columns.filter((col) => isNumericField(rows, col));
};

const getSmartStyleOptions = (
  rows: DataRow[],
  columns: string[],
  geoEnabled: boolean,
) => {
  const numericFields = getNumericFields(rows, columns);
  const nominalFields = columns.filter((col) => !numericFields.includes(col));

  return VISX_STYLE_OPTIONS.filter((option) => {
    if (option.value === 'GEO_POINT') {
      return (
        geoEnabled &&
        (numericFields.length >= 2 ||
          (nominalFields.length >= 1 && numericFields.length >= 1))
      );
    }
    if (option.value === 'CHOROPLETH') {
      return (
        geoEnabled && nominalFields.length >= 1 && numericFields.length >= 1
      );
    }
    return true;
  });
};

const getDefaultYAxis = (
  rows: DataRow[],
  columns: string[],
  xAxis?: string,
) => {
  const candidate = columns.find((col) => col !== xAxis);
  if (candidate) return candidate;
  if (rows.length === 0) return null;
  return Object.keys(rows[0]).find((key) => key !== xAxis) || null;
};

interface NewChartAnswerProps extends AnswerResultProps {
  /**
   * Optional callback fired whenever the user changes any chart-toolbar
   * picker (style / x / y / aggregation / series). The parent uses this to
   * mirror the chart into the Report tab without persisting on the server.
   */
  onChartChange?: (override: ChartOverride) => void;
}

export default function NewChartAnswer(props: NewChartAnswerProps) {
  const { threadResponse, onChartChange } = props;
  const { onGenerateNewChartAnswer, onAdjustNewChartAnswer } =
    usePromptThreadStore();
  const { canEdit, canAnalyze } = useThreadAccess();

  const [regenerating, setRegenerating] = useState(false);
  const [isAdjusted, setIsAdjusted] = useState(false);
  const [refineHint, setRefineHint] = useState('');
  const [refining, setRefining] = useState(false);
  const [geoPointRows, setGeoPointRows] = useState<DataRow[] | null>(null);
  const [geoPointLoading, setGeoPointLoading] = useState(false);
  const [geoPointError, setGeoPointError] = useState<string | null>(null);
  const [geoResolvedCount, setGeoResolvedCount] = useState(0);
  const [choroplethRows, setChoroplethRows] = useState<DataRow[] | null>(null);
  const [choroplethLoading, setChoroplethLoading] = useState(false);
  const [choroplethError, setChoroplethError] = useState<string | null>(null);
  const [choroplethResolvedCount, setChoroplethResolvedCount] = useState(0);
  const [form] = Form.useForm();

  const chartDetail = threadResponse.newChartDetail;
  const { error, status } = chartDetail || {};

  const [previewData, previewDataResult] = usePreviewDataMutation({
    onError: (err) => console.error(err),
  });

  const [createDashboardItem] = useCreateDashboardItemMutation({
    onError: (err) => console.error(err),
    onCompleted: () => {
      message.success('Successfully pinned New Chart to dashboard.');
    },
  });

  useEffect(() => {
    previewData({ variables: { where: { responseId: threadResponse.id } } });
  }, [previewData, threadResponse.id]);

  const rows = useMemo(() => {
    const { data, columns } = previewDataResult.data?.previewData || {};
    return (data || []).map((row) => {
      return (columns || []).reduce((acc, col, index) => {
        acc[col.name] = row[index];
        return acc;
      }, {} as DataRow);
    });
  }, [previewDataResult.data]);

  const columns = useMemo(() => {
    const { columns } = previewDataResult.data?.previewData || {};
    return (columns || []).map((col) => col.name);
  }, [previewDataResult.data]);

  // Re-seed the toolbar from the AI's design whenever the chartSchema
  // changes (first arrival, Regenerate, Refine). Subsequent user toolbar
  // edits don't touch chartSchema, so they survive between re-renders.
  const lastSeededSchemaRef = useRef<string | null>(null);
  useEffect(() => {
    if (!columns.length) return;
    const schema = (chartDetail?.chartSchema || null) as Record<
      string,
      any
    > | null;
    const schemaKey = JSON.stringify(schema);
    if (lastSeededSchemaRef.current === schemaKey) return;
    lastSeededSchemaRef.current = schemaKey;

    // New AntD-Plots design contract: LLM returns
    // { style, x_axis, y_axis, aggregation, series_field, description }
    // inside chartSchema. Older saved threadResponses might still hold a
    // legacy ECharts option blob (no `style` field) — we just fall back
    // to the heuristic defaults in that case.
    const designStyle = String(schema?.style || '').toUpperCase();
    const isNewDesign =
      schema &&
      designStyle &&
      VISX_STYLE_OPTIONS.some((o) => o.value === designStyle);

    if (isNewDesign) {
      form.setFieldsValue({
        style: designStyle,
        xAxis: schema!.x_axis || columns[0],
        yAxis:
          schema!.y_axis ||
          getDefaultYAxis(rows, columns, schema!.x_axis) ||
          columns[1] ||
          columns[0],
        aggregation: schema!.aggregation || 'sum',
        seriesField: schema!.series_field || undefined,
        color: schema!.color || undefined,
      });
      return;
    }

    // Legacy fallback (no AntD design in chartSchema): use the
    // chartType hint + heuristic field defaults as before.
    const currentValues = form.getFieldsValue(['style', 'xAxis', 'yAxis']);
    if (currentValues.style && currentValues.xAxis && currentValues.yAxis)
      return;

    const styleFromChart = String(
      chartDetail?.chartType || 'BAR',
    ).toUpperCase();
    const fallbackStyle = VISX_STYLE_OPTIONS.some(
      (option) => option.value === styleFromChart,
    )
      ? styleFromChart
      : 'BAR';
    const defaultXAxis = columns[0];
    const defaultYAxis = getDefaultYAxis(rows, columns, defaultXAxis);

    form.setFieldsValue({
      style: fallbackStyle,
      xAxis: defaultXAxis,
      yAxis: defaultYAxis,
    });
  }, [columns, rows, chartDetail?.chartSchema, chartDetail?.chartType, form]);

  const geoEnabled =
    process.env.NEXT_PUBLIC_SMART_CHARTS_GEO_ENABLED === 'true';

  const style = Form.useWatch('style', form) as string;
  const xAxis = Form.useWatch('xAxis', form) as string;
  const yAxis = Form.useWatch('yAxis', form) as string;
  const seriesField = Form.useWatch('seriesField', form) as string;
  const aggregation = (Form.useWatch('aggregation', form) as string) || 'sum';
  const color = Form.useWatch('color', form) as string;
  const xAxisIsNumeric = useMemo(
    () => isNumericField(rows, xAxis),
    [rows, xAxis],
  );

  // Mirror toolbar picks up to AnswerResult so the Report tab can pick up
  // the same chart settings without going through the server.
  useEffect(() => {
    if (!onChartChange) return;
    if (!style) return;
    onChartChange({
      style: style as ChartOverride['style'],
      xAxis,
      yAxis,
      aggregation: aggregation as ChartOverride['aggregation'],
      seriesField,
      color: color || undefined,
    });
  }, [onChartChange, style, xAxis, yAxis, aggregation, seriesField, color]);

  const shouldAutoGeocode =
    style === 'GEO_POINT' && Boolean(xAxis) && !xAxisIsNumeric;
  const shouldAutoResolveChoroplethCountry =
    style === 'CHOROPLETH' && Boolean(xAxis) && !xAxisIsNumeric;

  const styleOptions = useMemo(() => {
    return getSmartStyleOptions(rows, columns, geoEnabled);
  }, [rows, columns, geoEnabled]);

  useEffect(() => {
    const nextStyle = styleOptions[0]?.value;
    if (!nextStyle) return;
    if (!style || !styleOptions.some((option) => option.value === style)) {
      form.setFieldsValue({ style: nextStyle });
    }
  }, [styleOptions, style]);

  const geoMapping = (
    chartDetail?.chartSchema as Record<string, any> | undefined
  )?.__geoMapping as GeoMappingMetadata | undefined;

  useEffect(() => {
    logSmartChartsDebug('chart-selection', {
      responseId: threadResponse.id,
      runtime: 'VISX',
      style: style || 'BAR',
      xAxis,
      yAxis,
      rowCount: rows.length,
      columnCount: columns.length,
      geoEnabled,
      hasGeoMapping: Boolean(geoMapping),
      geoMappingCount: geoMapping?.mappings?.length || 0,
      geoUnresolvedCount: geoMapping?.unresolved?.length || 0,
      geoMappingSample: (geoMapping?.mappings || []).slice(0, 5),
    });
  }, [
    threadResponse.id,
    style,
    xAxis,
    yAxis,
    rows.length,
    columns.length,
    geoEnabled,
    geoMapping,
  ]);

  useEffect(() => {
    logSmartChartsDebug('preview-data-status', {
      responseId: threadResponse.id,
      loading: previewDataResult.loading,
      hasData: Boolean(previewDataResult.data?.previewData),
      rowCount: rows.length,
      columns,
    });
  }, [
    threadResponse.id,
    previewDataResult.loading,
    previewDataResult.data,
    rows.length,
    columns,
  ]);

  useEffect(() => {
    if (!shouldAutoGeocode || !xAxis || !rows.length) {
      setGeoPointRows(null);
      setGeoPointError(null);
      setGeoResolvedCount(0);
      setGeoPointLoading(false);
      return;
    }

    const cities = Array.from(
      new Set(
        rows
          .map((row) => String(row[xAxis] ?? '').trim())
          .filter((city) => city.length > 0),
      ),
    );

    if (!cities.length) {
      setGeoPointRows([]);
      setGeoResolvedCount(0);
      return;
    }

    let isCancelled = false;
    const fetchGeoPoints = async () => {
      setGeoPointLoading(true);
      setGeoPointError(null);

      try {
        const response = await fetch(withModelSetParam('/api/v1/geocode'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ cities }),
        });

        if (!response.ok) {
          throw new Error(`Geocoding request failed (${response.status})`);
        }

        const payload = (await response.json()) as {
          locations?: Record<string, GeocodePoint>;
        };

        const locations = payload.locations || {};
        const transformedRows = rows
          .map((row) => {
            const city = String(row[xAxis] ?? '').trim();
            const point = locations[city];
            if (!point) return null;
            return {
              ...row,
              __geo_lng: point.lng,
              __geo_lat: point.lat,
            };
          })
          .filter((row): row is DataRow => Boolean(row));

        if (!isCancelled) {
          setGeoPointRows(transformedRows);
          setGeoResolvedCount(transformedRows.length);
        }
      } catch (error) {
        if (!isCancelled) {
          setGeoPointRows([]);
          setGeoResolvedCount(0);
          setGeoPointError(
            error instanceof Error
              ? error.message
              : 'Unable to geocode city names right now.',
          );
        }
      } finally {
        if (!isCancelled) {
          setGeoPointLoading(false);
        }
      }
    };

    fetchGeoPoints();
    return () => {
      isCancelled = true;
    };
  }, [shouldAutoGeocode, rows, xAxis]);

  useEffect(() => {
    if (!shouldAutoResolveChoroplethCountry || !xAxis || !rows.length) {
      setChoroplethRows(null);
      setChoroplethError(null);
      setChoroplethResolvedCount(0);
      setChoroplethLoading(false);
      return;
    }

    const labels = Array.from(
      new Set(
        rows
          .map((row) => String(row[xAxis] ?? '').trim())
          .filter((label) => label.length > 0),
      ),
    );

    if (!labels.length) {
      setChoroplethRows([]);
      setChoroplethResolvedCount(0);
      return;
    }

    let isCancelled = false;
    const fetchChoroplethCountries = async () => {
      setChoroplethLoading(true);
      setChoroplethError(null);

      try {
        const response = await fetch(withModelSetParam('/api/v1/geocode'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ cities: labels }),
        });

        if (!response.ok) {
          throw new Error(
            `Country mapping request failed (${response.status})`,
          );
        }

        const payload = (await response.json()) as {
          countries?: Record<string, GeocodeCountry>;
        };

        const countries = payload.countries || {};
        const transformedRows = rows
          .map((row) => {
            const sourceLabel = String(row[xAxis] ?? '').trim();
            const country = countries[sourceLabel];
            const countryCode = String(country?.countryCode || '').trim();
            const countryName = String(country?.countryName || '').trim();
            if (!countryCode && !countryName) return null;
            return {
              ...row,
              __geo_country_key: countryCode || countryName,
              __geo_country_code: countryCode,
              __geo_country_name: countryName,
            };
          })
          .filter((row): row is DataRow => Boolean(row));

        if (!isCancelled) {
          setChoroplethRows(transformedRows);
          setChoroplethResolvedCount(transformedRows.length);
        }
      } catch (error) {
        if (!isCancelled) {
          setChoroplethRows([]);
          setChoroplethResolvedCount(0);
          setChoroplethError(
            error instanceof Error
              ? error.message
              : 'Unable to map values to countries right now.',
          );
        }
      } finally {
        if (!isCancelled) {
          setChoroplethLoading(false);
        }
      }
    };

    fetchChoroplethCountries();
    return () => {
      isCancelled = true;
    };
  }, [shouldAutoResolveChoroplethCountry, rows, xAxis]);

  const isGenerating = !getIsChartFinished(status);
  const loading = previewDataResult.loading || regenerating;

  const generationMessage =
    status === ChartTaskStatus.FETCHING
      ? 'Preparing data for Smart Charts...'
      : 'Generating Smart Chart...';

  const onRegenerate = () => {
    attachLoading(onGenerateNewChartAnswer, setRegenerating)(threadResponse.id);
    setIsAdjusted(false);
  };

  const onReload = () => {
    Modal.confirm({
      title: 'Are you sure you want to regenerate the New Chart?',
      onOk: onRegenerate,
    });
  };

  const onAdjust = async () => {
    message.success('Visx chart settings applied locally.');

    setIsAdjusted(false);
  };

  const onRefine = async () => {
    const hint = refineHint.trim();
    if (!hint) return;
    try {
      await attachLoading(
        async () =>
          onAdjustNewChartAnswer(threadResponse.id, {
            // chartType is required by the legacy GraphQL input shape; pass
            // a harmless default so the resolver accepts it. The new AntD
            // adjustment pipeline ignores `chartType` when `hint` is set.
            chartType: ChartType.BAR,
            hint,
          } as any),
        setRefining,
      )();
      setRefineHint('');
    } catch (err) {
      console.error('[NewChartAnswer] Refine failed:', err);
      message.error('Failed to refine chart with AI');
    }
  };

  const onPin = () => {
    Modal.confirm({
      title: 'Pin this New Chart to dashboard?',
      okText: 'Save',
      onOk: async () =>
        await createDashboardItem({
          variables: {
            data: {
              itemType: DashboardItemType.NEW_CHART,
              responseId: threadResponse.id,
            },
          },
        }),
    });
  };

  if (error) {
    return (
      <div className="p-6">
        <Alert
          message={error.shortMessage}
          description={error.message}
          type="error"
          showIcon
        />
        <div className="text-center mt-4">
          <Button icon={<ReloadOutlined />} onClick={onReload}>
            Regenerate
          </Button>
        </div>
      </div>
    );
  }

  if (!chartDetail) {
    return (
      <div className="p-6">
        <Alert
          message="Smart Chart not generated yet"
          description="Generate once to get a recommended chart from your result data."
          type="info"
          showIcon
        />
        <div className="text-center mt-4">
          <Button
            type="primary"
            onClick={() => onGenerateNewChartAnswer(threadResponse.id)}
          >
            Generate Smart Chart
          </Button>
        </div>
      </div>
    );
  }

  if (isGenerating) {
    return (
      <div className="p-6">
        <Alert
          className="mb-4"
          message={generationMessage}
          description="You can keep exploring while Smart Charts finishes."
          type="info"
          showIcon
        />
        <Skeleton active paragraph={{ rows: 4 }} title={false} />
      </div>
    );
  }

  const chartRows = shouldAutoGeocode
    ? geoPointRows || []
    : shouldAutoResolveChoroplethCountry
      ? choroplethRows || []
      : rows;
  const chartXAxis = shouldAutoGeocode
    ? '__geo_lng'
    : shouldAutoResolveChoroplethCountry
      ? '__geo_country_key'
      : xAxis;
  const chartYAxis = shouldAutoGeocode ? '__geo_lat' : yAxis;

  return (
    <Skeleton active loading={loading} paragraph={{ rows: 4 }} title={false}>
      <div className="p-6">
        <div className="mb-4">
          {/* Prefer the AI design's per-chart description; fall back to
              the chart-detail's overall description for legacy responses. */}
          {(chartDetail?.chartSchema as any)?.description ||
            chartDetail?.description}
        </div>
        <Space wrap className="mb-4">
          <Form
            form={form}
            layout="inline"
            onValuesChange={() => setIsAdjusted(true)}
          >
            <Form.Item name="style" label="Style">
              <Select style={{ width: 180 }} options={styleOptions} />
            </Form.Item>
            <Form.Item name="xAxis" label="X">
              <Select
                style={{ width: 180 }}
                options={columns.map((col) => ({ label: col, value: col }))}
              />
            </Form.Item>
            <Form.Item name="yAxis" label="Y">
              <Select
                style={{ width: 180 }}
                options={columns.map((col) => ({ label: col, value: col }))}
              />
            </Form.Item>
            <Form.Item name="aggregation" label="Agg" initialValue="sum">
              <Select style={{ width: 130 }} options={AGGREGATION_OPTIONS} />
            </Form.Item>
            {SERIES_STYLES.has(style) && (
              <Form.Item name="seriesField" label="Series">
                <Select
                  allowClear
                  style={{ width: 180 }}
                  placeholder="Pick a series field"
                  options={columns
                    .filter((col) => col !== xAxis && col !== yAxis)
                    .map((col) => ({ label: col, value: col }))}
                />
              </Form.Item>
            )}
            {/* Single-color override. Disabled for grouped/stacked styles
                because they need a palette, not a single hue. */}
            {!SERIES_STYLES.has(style) && (
              <Form.Item name="color" label="Color">
                <ColorPicker
                  size="small"
                  format="hex"
                  showText
                  allowClear
                  presets={[
                    {
                      label: 'Common',
                      colors: [
                        '#1570EF',
                        '#FF4D4F',
                        '#52C41A',
                        '#FAAD14',
                        '#722ED1',
                        '#13C2C2',
                        '#EB2F96',
                        '#262626',
                      ],
                    },
                  ]}
                  // ColorPicker emits a Color object — convert to a hex
                  // string so the form value matches what the AI emits.
                  onChange={(_value, hex) => form.setFieldValue('color', hex)}
                  value={color || undefined}
                />
              </Form.Item>
            )}
          </Form>
          {isAdjusted && canEdit && (
            <Button type="primary" onClick={onAdjust}>
              Apply
            </Button>
          )}
          <Button icon={<ReloadOutlined />} onClick={onReload}>
            Regenerate
          </Button>
          {canAnalyze && <Button onClick={onPin}>Pin</Button>}
        </Space>

        {/* Refine: free-form natural-language hint sent to the AI
            adjustment pipeline. Reseeds the toolbar from the AI's reply. */}
        {canEdit && (
          <Space.Compact
            className="mb-4"
            style={{ width: '100%', maxWidth: 720 }}
          >
            <Input
              placeholder='Refine with AI: "show as donut", "average instead of sum", "break down by region"…'
              value={refineHint}
              onChange={(e) => setRefineHint(e.target.value)}
              onPressEnter={onRefine}
              disabled={refining}
              allowClear
            />
            <Button
              type="primary"
              onClick={onRefine}
              loading={refining}
              disabled={!refineHint.trim()}
            >
              Refine
            </Button>
          </Space.Compact>
        )}

        {shouldAutoGeocode && (
          <Alert
            className="mb-4"
            type={geoPointError ? 'warning' : 'info'}
            showIcon
            message={
              geoPointLoading
                ? 'Converting city names to map coordinates...'
                : 'City names converted for Geo Point map'
            }
            description={
              geoPointError
                ? geoPointError
                : `Mapped ${geoResolvedCount} rows with city coordinates.`
            }
          />
        )}

        {shouldAutoResolveChoroplethCountry && (
          <Alert
            className="mb-4"
            type={choroplethError ? 'warning' : 'info'}
            showIcon
            message={
              choroplethLoading
                ? 'Mapping labels to countries for choropleth...'
                : 'Country mapping ready for choropleth'
            }
            description={
              choroplethError
                ? choroplethError
                : `Mapped ${choroplethResolvedCount} rows to country keys.`
            }
          />
        )}

        <AntDesignSmartChart
          rows={chartRows}
          xAxis={chartXAxis}
          yAxis={chartYAxis}
          seriesField={seriesField}
          aggregation={aggregation as any}
          color={color || undefined}
          style={(style || 'BAR') as VisxStyle}
          geoMapping={geoMapping}
        />
      </div>
    </Skeleton>
  );
}
