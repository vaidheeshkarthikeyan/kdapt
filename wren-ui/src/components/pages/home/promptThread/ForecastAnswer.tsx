/**
 * ForecastAnswer — renders a probabilistic fan chart forecast inline inside
 * the chat thread, using the darts-prediction container as the backend.
 *
 * Feature flag: NEXT_PUBLIC_FORECAST_ENABLED must be "true" (build-time).
 * The parent tab is shown/hidden by AnswerResult.tsx which already checks
 * the flag — this component is an additional guard.
 */
import { useState, useEffect, useMemo, useCallback } from 'react';
import {
  Alert,
  Button,
  Form,
  InputNumber,
  Modal,
  Select,
  Skeleton,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
} from 'antd';
import LineChartOutlined from '@ant-design/icons/LineChartOutlined';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import { Props as AnswerResultProps } from '@/components/pages/home/promptThread/AnswerResult';
import {
  useCountRecordsMutation,
  usePreviewDataMutation,
} from '@/apollo/client/graphql/home.generated';
import usePromptThreadStore from '@/components/pages/home/promptThread/store';
import ElapsedStatus from '@/components/report/ElapsedStatus';

const { Text } = Typography;

const FORECAST_ENABLED = process.env.NEXT_PUBLIC_FORECAST_ENABLED === 'true';

const SUPPORTED_MODELS = [
  { label: 'Exponential Smoothing', value: 'exponential_smoothing' },
  { label: 'ARIMA', value: 'arima' },
  { label: 'Prophet', value: 'prophet' },
  { label: 'Linear Regression', value: 'linear_regression' },
];

const FREQUENCY_OPTIONS = [
  { label: 'Daily (D)', value: 'D' },
  { label: 'Weekly (W)', value: 'W' },
  { label: 'Month Start (MS)', value: 'MS' },
  { label: 'Quarterly (QS)', value: 'QS' },
  { label: 'Annual (AS)', value: 'AS' },
];

// ---------------------------------------------------------------------------
// Frequency auto-detection from preview data
// ---------------------------------------------------------------------------

/** Detect the most likely pandas frequency from an array of date strings. */
function detectFrequency(dates: string[]): {
  freq: string;
  label: string;
  medianGapDays: number;
} {
  const parsed = dates
    .map((d) => new Date(d))
    .filter((d) => !isNaN(d.getTime()))
    .sort((a, b) => a.getTime() - b.getTime());

  if (parsed.length < 2)
    return { freq: 'MS', label: 'Monthly', medianGapDays: 30 };

  const gaps = parsed
    .slice(1)
    .map((d, i) => (d.getTime() - parsed[i].getTime()) / 86_400_000);
  gaps.sort((a, b) => a - b);
  const medianGapDays = gaps[Math.floor(gaps.length / 2)];

  if (medianGapDays <= 1.5) return { freq: 'D', label: 'Daily', medianGapDays };
  if (medianGapDays <= 9) return { freq: 'W', label: 'Weekly', medianGapDays };
  if (medianGapDays <= 35)
    return { freq: 'MS', label: 'Monthly', medianGapDays };
  if (medianGapDays <= 100)
    return { freq: 'QS', label: 'Quarterly', medianGapDays };
  return { freq: 'AS', label: 'Annual', medianGapDays };
}

/** Return the recommended forecast horizon (periods) for a frequency. */
function defaultPeriods(freq: string): number {
  return { D: 30, W: 12, MS: 12, QS: 8, AS: 3 }[freq] ?? 12;
}

/**
 * Return the recommended model list and an optional warning.
 * ExponentialSmoothing needs >= 2 * seasonal_periods training points:
 *   D→7, W→52, MS→12, QS→4, AS→1
 */
function recommendModels(
  freq: string,
  n: number,
): { models: string[]; warning: string | null } {
  const seasonalPeriods: Record<string, number> = {
    D: 7,
    W: 52,
    MS: 12,
    QS: 4,
    AS: 1,
  };
  const sp = seasonalPeriods[freq] ?? 12;

  if (n < 10) {
    return {
      models: ['arima'],
      warning: `Only ${n} data points — using ARIMA only. At least 10 points are recommended.`,
    };
  }

  if (freq === 'W' && n < 104) {
    // Weekly with annual seasonality needs 2 years of history for ExponentialSmoothing
    return {
      models: ['arima', 'prophet', 'linear_regression'],
      warning: `Weekly series with ${n} points: ExponentialSmoothing requires ≥104 weekly points for reliable seasonal fitting. Using ARIMA, Prophet, and Linear Regression instead.`,
    };
  }

  if (n < sp * 2) {
    return {
      models: ['arima', 'prophet'],
      warning: `${n} points is below the 2×seasonal-period threshold (${sp * 2}) for ExponentialSmoothing. Using ARIMA and Prophet only.`,
    };
  }

  return {
    models: ['exponential_smoothing', 'arima', 'prophet'],
    warning: null,
  };
}

// ---------------------------------------------------------------------------
// Heuristic: is this column likely a date?
// ---------------------------------------------------------------------------
const DATE_TYPE_PATTERNS = /date|time|timestamp|period|month|year|week/i;
const DATE_NAME_PATTERNS = /date|time|period|month|year|week|day/i;

function isLikelyDateColumn(name: string, type?: string): boolean {
  if (type && DATE_TYPE_PATTERNS.test(type)) return true;
  return DATE_NAME_PATTERNS.test(name);
}

// ---------------------------------------------------------------------------
// MetricsTable
// ---------------------------------------------------------------------------

function MetricsTable({ results }: { results: Record<string, any> }) {
  if (!results?.predictions) return null;

  const data = Object.entries(results.predictions)
    .filter(([, pred]: any) => pred.status === 'success')
    .map(([model, pred]: any, idx) => ({
      key: idx,
      model: model
        .replace(/_/g, ' ')
        .replace(/\b\w/g, (c: string) => c.toUpperCase()),
      mae:
        pred.metrics?.MAE != null
          ? pred.metrics.MAE.toLocaleString('en-US', {
              maximumFractionDigits: 2,
            })
          : '—',
      rmse:
        pred.metrics?.RMSE != null
          ? pred.metrics.RMSE.toLocaleString('en-US', {
              maximumFractionDigits: 2,
            })
          : '—',
      mape:
        pred.metrics?.MAPE != null ? `${pred.metrics.MAPE.toFixed(1)}%` : '—',
      execMs:
        pred.execution_time_ms != null
          ? `${Math.round(pred.execution_time_ms)} ms`
          : '—',
    }));

  if (!data.length) return null;

  const columns = [
    { title: 'Model', dataIndex: 'model', key: 'model' },
    { title: 'MAE', dataIndex: 'mae', key: 'mae' },
    { title: 'RMSE', dataIndex: 'rmse', key: 'rmse' },
    { title: 'MAPE', dataIndex: 'mape', key: 'mape' },
    { title: 'Runtime', dataIndex: 'execMs', key: 'execMs' },
  ];

  return (
    <div className="mt-4">
      <Text strong>Backtest accuracy metrics</Text>
      <Table
        size="small"
        className="mt-2"
        dataSource={data}
        columns={columns}
        pagination={false}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ForecastAnswer(props: AnswerResultProps) {
  const { threadResponse } = props;
  const forecastDetail = (threadResponse as any).forecastDetail;
  const { onGenerateForecastAnswer } = usePromptThreadStore();

  const [form] = Form.useForm();
  const [configModalOpen, setConfigModalOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [autoDetectWarning, setAutoDetectWarning] = useState<string | null>(
    null,
  );

  const [previewData, previewDataResult] = usePreviewDataMutation({
    onError: (err) => console.error('ForecastAnswer preview error:', err),
  });

  // Pre-flight COUNT(*) so the loading status can show a progress bar
  // while sql_executor is fetching the time-series data inside the AI
  // service. The number is purely informational here — the forecast
  // pipeline still pulls all rows itself.
  const [countRecords, countRecordsResult] = useCountRecordsMutation({
    onError: (err) => console.error('ForecastAnswer count error:', err),
  });
  const progressTarget: number | null =
    (countRecordsResult.data?.countRecords as any)?.count ?? null;

  useEffect(() => {
    previewData({ variables: { where: { responseId: threadResponse.id } } });
    countRecords({ variables: { responseId: threadResponse.id } });
  }, [previewData, countRecords, threadResponse.id]);

  // Build column options + detect date column / frequency from preview data
  const {
    columnOptions,
    suggestedDateCol,
    suggestedFreq,
    suggestedPeriods,
    suggestedModels,
    detectionWarning,
  } = useMemo(() => {
    const { columns, data: rows } = previewDataResult.data?.previewData || {};
    if (!columns?.length) {
      return {
        columnOptions: [],
        suggestedDateCol: null,
        suggestedFreq: 'MS',
        suggestedPeriods: 12,
        suggestedModels: ['exponential_smoothing', 'arima', 'prophet'],
        detectionWarning: null,
      };
    }

    const opts = columns.map((col: any) => ({
      label: col.name,
      value: col.name,
    }));

    // Find the first date-like column
    const dateCol = columns.find((col: any) =>
      isLikelyDateColumn(col.name, col.type),
    );
    const suggestedDateCol = dateCol?.name ?? null;

    // If we found a date column and have row data, detect frequency
    if (suggestedDateCol && rows?.length >= 2) {
      const dateIdx = columns.findIndex(
        (c: any) => c.name === suggestedDateCol,
      );
      const dateValues: string[] = rows
        .map((row: any[]) =>
          row[dateIdx] != null ? String(row[dateIdx]) : null,
        )
        .filter(Boolean) as string[];

      const { freq, label } = detectFrequency(dateValues);
      const periods = defaultPeriods(freq);
      const { models, warning } = recommendModels(freq, rows.length);

      return {
        columnOptions: opts,
        suggestedDateCol,
        suggestedFreq: freq,
        suggestedPeriods: periods,
        suggestedModels: models,
        detectionWarning: warning
          ? `Auto-detected ${label} frequency. ${warning}`
          : `Auto-detected ${label} frequency (${freq}).`,
      };
    }

    return {
      columnOptions: opts,
      suggestedDateCol,
      suggestedFreq: 'MS',
      suggestedPeriods: 12,
      suggestedModels: ['exponential_smoothing', 'arima', 'prophet'],
      detectionWarning: null,
    };
  }, [previewDataResult.data]);

  if (!FORECAST_ENABLED) return null;

  const status = forecastDetail?.status?.toLowerCase();
  const isFetching = !forecastDetail || status === 'fetching';
  const isGenerating = status === 'generating';
  const isFailed = status === 'failed';
  const isFinished = status === 'finished';

  const openConfigModal = () => {
    form.setFieldsValue({
      dateColumn: suggestedDateCol ?? undefined,
      frequency: suggestedFreq,
      periods: suggestedPeriods,
      models: suggestedModels,
      trainSplit: 0.85,
      numSamples: 200,
    });
    setAutoDetectWarning(detectionWarning);
    setConfigModalOpen(true);
  };

  const onLaunch = () => {
    if (!forecastDetail) {
      openConfigModal();
      return;
    }
    Modal.confirm({
      title: 'Re-run forecast?',
      content: 'This will overwrite the current forecast. Continue?',
      onOk: openConfigModal,
    });
  };

  const onSubmitConfig = async () => {
    try {
      const values = await form.validateFields();
      setGenerating(true);
      setConfigModalOpen(false);
      await onGenerateForecastAnswer(threadResponse.id, {
        dateColumn: values.dateColumn,
        targetColumn: values.targetColumn,
        periods: values.periods ?? 12,
        frequency: values.frequency ?? 'MS',
        models: values.models ?? ['exponential_smoothing', 'arima', 'prophet'],
        trainSplit: values.trainSplit ?? 0.85,
        numSamples: values.numSamples ?? 200,
        title: values.title || threadResponse.question,
      });
    } catch (err) {
      console.error('Forecast form error:', err);
    } finally {
      setGenerating(false);
    }
  };

  // Not yet triggered
  if (!forecastDetail && !generating) {
    return (
      <div className="p-6">
        <Alert
          message="Probabilistic forecast not generated yet"
          description="Click below to configure and run a darts-based fan chart forecast on this query's time-series result. The forecast is saved automatically and will be available when you return to this thread."
          type="info"
          showIcon
        />
        <div className="text-center mt-4">
          <Button
            type="primary"
            icon={<LineChartOutlined />}
            onClick={onLaunch}
          >
            Configure &amp; Forecast
          </Button>
        </div>
        <ConfigModal
          open={configModalOpen}
          form={form}
          columnOptions={columnOptions}
          autoDetectWarning={autoDetectWarning}
          onOk={onSubmitConfig}
          onCancel={() => setConfigModalOpen(false)}
        />
      </div>
    );
  }

  // In-flight
  if (generating || isFetching || isGenerating) {
    const inFetchPhase = isFetching || generating;
    const modelsStr =
      forecastDetail?.input?.models?.join(', ') || 'forecast models';
    const description = inFetchPhase
      ? 'Pulling time-series data from the database. This step is bounded by the engine_timeout setting on the AI service.'
      : `Training ${modelsStr} on the data. May take 30–120s depending on dataset size and model count.`;
    return (
      <div className="p-6">
        <Alert
          className="mb-4"
          message={
            inFetchPhase ? 'Fetching time-series data' : 'Running forecast'
          }
          description={description}
          type="info"
          showIcon
        />
        <Skeleton active paragraph={{ rows: 6 }} title={false} />
        <ElapsedStatus
          running
          label={
            inFetchPhase
              ? 'Fetching records…'
              : `Training forecast models (${modelsStr})…`
          }
          progressTarget={inFetchPhase ? progressTarget : null}
        />
      </div>
    );
  }

  // Failed
  if (isFailed) {
    const errMsg =
      (forecastDetail.error as any)?.message ||
      String(forecastDetail.error) ||
      'Unknown error';
    return (
      <div className="p-6">
        <Alert
          message="Forecast failed"
          description={errMsg}
          type="error"
          showIcon
        />
        <div className="text-center mt-4">
          <Button icon={<ReloadOutlined />} onClick={onLaunch}>
            Retry
          </Button>
        </div>
        <ConfigModal
          open={configModalOpen}
          form={form}
          columnOptions={columnOptions}
          autoDetectWarning={autoDetectWarning}
          onOk={onSubmitConfig}
          onCancel={() => setConfigModalOpen(false)}
        />
      </div>
    );
  }

  // Finished — show the Plotly iframe + metrics table
  const plotlyHtml = forecastDetail?.plotlyHtml as string | undefined;
  const results = forecastDetail?.results as Record<string, any> | undefined;
  const savedInput = forecastDetail?.input;

  return (
    <div className="p-6">
      <Space className="mb-4" wrap align="center">
        <Button icon={<ReloadOutlined />} onClick={onLaunch}>
          Re-run Forecast
        </Button>
        <Tooltip title="The forecast chart and metrics are saved with this thread and will reload automatically next time you open it.">
          <Tag icon={<SaveOutlined />} color="green">
            Saved
          </Tag>
        </Tooltip>
        {savedInput?.frequency && (
          <Text type="secondary" style={{ fontSize: 12 }}>
            {savedInput.frequency} · {savedInput.periods ?? '—'} periods ·{' '}
            {(savedInput.models || []).join(', ')}
          </Text>
        )}
      </Space>

      {isFinished && plotlyHtml ? (
        <iframe
          srcDoc={plotlyHtml}
          sandbox="allow-scripts"
          style={{
            width: '100%',
            height: 600,
            border: 'none',
            borderRadius: 4,
          }}
          title="Probabilistic forecast fan chart"
        />
      ) : (
        <Alert message="No chart data available." type="warning" showIcon />
      )}

      {results && <MetricsTable results={results} />}

      <ConfigModal
        open={configModalOpen}
        form={form}
        columnOptions={columnOptions}
        autoDetectWarning={autoDetectWarning}
        onOk={onSubmitConfig}
        onCancel={() => setConfigModalOpen(false)}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// ConfigModal
// ---------------------------------------------------------------------------

function ConfigModal({
  open,
  form,
  columnOptions,
  autoDetectWarning,
  onOk,
  onCancel,
}: {
  open: boolean;
  form: ReturnType<typeof Form.useForm>[0];
  columnOptions: { label: string; value: string }[];
  autoDetectWarning: string | null;
  onOk: () => void;
  onCancel: () => void;
}) {
  return (
    <Modal
      title="Configure Forecast"
      open={open}
      onOk={onOk}
      onCancel={onCancel}
      okText="Run Forecast"
      width={520}
    >
      {autoDetectWarning && (
        <Alert
          className="mb-4"
          message={autoDetectWarning}
          type="info"
          showIcon
        />
      )}
      <Form form={form} layout="vertical">
        <Form.Item
          name="dateColumn"
          label="Date column"
          rules={[{ required: true, message: 'Required' }]}
        >
          <Select
            options={columnOptions}
            placeholder="e.g. date, month, period"
            allowClear
            showSearch
          />
        </Form.Item>
        <Form.Item
          name="targetColumn"
          label="Value column"
          rules={[{ required: true, message: 'Required' }]}
        >
          <Select
            options={columnOptions}
            placeholder="e.g. revenue, sales, amount"
            allowClear
            showSearch
          />
        </Form.Item>
        <Form.Item name="periods" label="Forecast horizon (periods)">
          <InputNumber min={1} max={120} style={{ width: '100%' }} />
        </Form.Item>
        <Form.Item name="frequency" label="Series frequency">
          <Select options={FREQUENCY_OPTIONS} />
        </Form.Item>
        <Form.Item name="models" label="Models to run">
          <Select mode="multiple" options={SUPPORTED_MODELS} />
        </Form.Item>
        <Form.Item name="trainSplit" label="Train split (0–1)">
          <InputNumber
            min={0.5}
            max={0.95}
            step={0.05}
            style={{ width: '100%' }}
          />
        </Form.Item>
        <Form.Item name="numSamples" label="Monte-Carlo samples">
          <InputNumber
            min={50}
            max={1000}
            step={50}
            style={{ width: '100%' }}
          />
        </Form.Item>
      </Form>
    </Modal>
  );
}
