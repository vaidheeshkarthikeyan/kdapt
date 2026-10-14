// SavedFullReportViewer — opens a previously saved Full Report.
//
// On mount it:
//   1. Re-runs the AI pipeline against the latest data via
//      `generateThreadResponseFullReport`. Server-side cache (10-min TTL)
//      makes warm hits instant.
//   2. Re-fetches all records via `fullRecords` (server reads from the
//      same cache, so the underlying SQL only runs once).
//   3. Polls the thread response for status updates.
//   4. Once finished, renders structured answer + paginated records using
//      the saved `groupByConfig` and `rowsPerPage`. The user can still
//      tweak both at view time without re-saving.
//
// The Refresh button forces a fresh pipeline run by re-firing the same
// mutation (rows are cached server-side; if the cache TTL expired or the
// underlying data changed, the next fetch picks up the new data).

import { useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import {
  Alert,
  Button,
  InputNumber,
  message,
  Skeleton,
  Space,
  Typography,
} from 'antd';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import PrinterOutlined from '@ant-design/icons/PrinterOutlined';
import {
  useCountRecordsMutation,
  useFullRecordsMutation,
  useGenerateThreadResponseFullReportMutation,
  useThreadResponseQuery,
} from '@/apollo/client/graphql/home.generated';
import type { CommonSavedFullReportFragment } from '@/apollo/client/graphql/savedFullReport.generated';
import ElapsedStatus from '@/components/report/ElapsedStatus';
import FullReportRenderer from '@/components/report/full/FullReportRenderer';
import GroupByPicker from '@/components/report/full/GroupByPicker';
import type {
  ColumnMeta,
  FullReportData,
  GroupByConfig,
  StructuredAnswer,
  SuggestedGroupings,
} from '@/components/report/full/types';

const ExportFullReportPdfButton = dynamic(
  () => import('@/components/report/full/ExportFullReportPdfButton'),
  { ssr: false },
);

const FINISHED_STATUSES = new Set(['FINISHED', 'FAILED', 'STOPPED']);
const POLL_INTERVAL_MS = 1000;

const EMPTY_ANSWER: StructuredAnswer = {
  executive_summary: '',
  kpis: [],
  key_findings: [],
  narrative: '',
  recommendations: [],
};
const EMPTY_GROUPINGS: SuggestedGroupings = {
  primary: null,
  secondary: null,
  subtotal_columns: [],
};

const FULL_REPORT_MAX_ROWS_HINT = (() => {
  const raw = process.env.NEXT_PUBLIC_FULL_REPORT_MAX_ROWS;
  const n = raw ? Number(raw) : NaN;
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 25_000;
})();

interface Props {
  savedFullReport: CommonSavedFullReportFragment;
}

export default function SavedFullReportViewer({ savedFullReport }: Props) {
  // Saved snapshot of grouping + rows-per-page. View-time tweaks land in
  // local state but do NOT mutate the saved record.
  const savedGroupBy = (savedFullReport.groupByConfig as GroupByConfig) ?? {
    groupBy: [],
    subtotalColumns: [],
  };
  const [groupByConfig, setGroupByConfig] =
    useState<GroupByConfig>(savedGroupBy);
  const [rowsPerPage, setRowsPerPage] = useState<number | null>(
    savedFullReport.rowsPerPage ?? null,
  );

  // Re-pull the thread response so we can poll fullReportDetail status
  // while the AI pipeline runs.
  const {
    data: threadResponseData,
    refetch: refetchThreadResponse,
    startPolling,
    stopPolling,
  } = useThreadResponseQuery({
    variables: { responseId: savedFullReport.threadResponseId },
    fetchPolicy: 'cache-and-network',
  });
  const threadResponse = threadResponseData?.threadResponse;
  const fullReportDetail =
    (threadResponse as any)?.fullReportDetail || null;
  const status: string | undefined = fullReportDetail?.status;
  const isFinished = status === 'FINISHED';
  const isFinalized = !!status && FINISHED_STATUSES.has(status);

  // Fetch all records (cap-limited).
  const [fullRecords, fullRecordsResult] = useFullRecordsMutation({
    onError: (err) => {
      console.error(err);
      message.error('Failed to fetch report records.');
    },
  });

  // Pre-flight COUNT(*) for the records-fetch progress bar.
  const [countRecords, countRecordsResult] = useCountRecordsMutation({
    onError: (err) => console.error(err),
  });
  const progressTarget: number | null =
    (countRecordsResult.data?.countRecords as any)?.count ?? null;

  // Trigger the AI pipeline.
  const [generateFullReport, generateFullReportResult] =
    useGenerateThreadResponseFullReportMutation({
      onError: (err) => {
        console.error(err);
        message.error('Failed to start Full Report generation.');
      },
    });

  // Trigger generation once on mount; the home-page-level poller is not
  // active on this route, so we manage polling here directly.
  const triggeredRef = useRef<number | null>(null);
  useEffect(() => {
    if (triggeredRef.current === savedFullReport.threadResponseId) return;
    triggeredRef.current = savedFullReport.threadResponseId;
    countRecords({
      variables: { responseId: savedFullReport.threadResponseId },
    });
    (async () => {
      await generateFullReport({
        variables: { responseId: savedFullReport.threadResponseId },
      });
      // After AI mutation returns, the row cache is populated; this fetch
      // hits the cache.
      fullRecords({
        variables: { responseId: savedFullReport.threadResponseId },
      });
      startPolling(POLL_INTERVAL_MS);
    })();
    return () => stopPolling();
  }, [savedFullReport.threadResponseId]);

  // Stop polling once the AI pipeline finalizes.
  useEffect(() => {
    if (isFinalized) stopPolling();
  }, [isFinalized, stopPolling]);

  // Refresh button — re-trigger the pipeline (cache TTL is 10 min, so
  // beyond that the next fetch pulls fresh data).
  const handleRefresh = async () => {
    triggeredRef.current = null; // allow re-trigger
    await generateFullReport({
      variables: { responseId: savedFullReport.threadResponseId },
    });
    await fullRecords({
      variables: { responseId: savedFullReport.threadResponseId },
    });
    refetchThreadResponse();
    startPolling(POLL_INTERVAL_MS);
  };

  const handlePrint = () => window.print();

  const recordsPayload = fullRecordsResult.data?.fullRecords;
  const { columns, rows } = useMemo(() => {
    if (!recordsPayload)
      return { columns: [] as ColumnMeta[], rows: [] as any[][] };
    const rawCols = (recordsPayload as any).columns || [];
    const cols: ColumnMeta[] = rawCols.map((c: any) =>
      typeof c === 'string'
        ? { name: c, type: '' }
        : { name: c.name, type: c.type || '' },
    );
    const rs: any[][] = (recordsPayload as any).data || [];
    return { columns: cols, rows: rs };
  }, [recordsPayload]);

  const aiAnswer: StructuredAnswer =
    fullReportDetail?.structuredAnswer || EMPTY_ANSWER;
  const aiGroupings: SuggestedGroupings =
    fullReportDetail?.suggestedGroupings || EMPTY_GROUPINGS;

  const reportData: FullReportData | null = useMemo(() => {
    if (!isFinished || !columns.length || !threadResponse) return null;
    return {
      question: savedFullReport.name || threadResponse.question || '',
      sql: threadResponse.sql || '',
      rowCount: fullReportDetail?.rowCount ?? rows.length,
      columns,
      rows,
      structuredAnswer: aiAnswer,
      suggestedGroupings: aiGroupings,
      generatedAt: new Date().toISOString(),
    };
  }, [
    isFinished,
    columns,
    rows,
    threadResponse,
    fullReportDetail,
    aiAnswer,
    aiGroupings,
    savedFullReport.name,
  ]);

  const loadingRecords = fullRecordsResult.loading;
  const startingPipeline =
    generateFullReportResult.loading || (!!fullReportDetail && !isFinalized);
  const truncated: boolean = !!fullReportDetail?.truncated;

  if (status === 'FAILED') {
    const msg =
      (fullReportDetail?.error as any)?.message ||
      'Full report generation failed.';
    return (
      <div style={{ flex: 1, padding: 24 }}>
        <Alert
          message="Full report failed"
          description={msg}
          type="error"
          showIcon
        />
      </div>
    );
  }

  if (loadingRecords || startingPipeline || !isFinished) {
    const total = fullReportDetail?.rowCount ?? null;
    const phase: 'fetching' | 'generating' =
      total === null ? 'fetching' : 'generating';
    return (
      <div style={{ flex: 1, padding: 24 }}>
        <Skeleton active paragraph={{ rows: 8 }} title={false} />
        <ElapsedStatus
          running
          label={
            phase === 'fetching'
              ? 'Fetching records…'
              : 'Generating structured report…'
          }
          maxRows={
            phase === 'fetching' && total == null && progressTarget == null
              ? FULL_REPORT_MAX_ROWS_HINT
              : undefined
          }
          progressTarget={total ?? progressTarget}
          actualRows={phase === 'generating' ? total : null}
        />
      </div>
    );
  }

  if (!reportData) {
    return (
      <div style={{ flex: 1, padding: 24 }}>
        <Alert
          message="No data available"
          description="Could not load report data."
          type="warning"
          showIcon
        />
      </div>
    );
  }

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {/* Toolbar */}
      <div
        className="no-print"
        style={{
          padding: '8px 16px',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          flexWrap: 'wrap',
          flexShrink: 0,
        }}
      >
        <Space size="small" wrap align="center">
          <GroupByPicker
            columns={columns}
            config={groupByConfig}
            onChange={setGroupByConfig}
          />
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Rows / page
          </Typography.Text>
          <InputNumber
            size="small"
            min={5}
            max={200}
            step={5}
            placeholder="auto"
            style={{ width: 80 }}
            value={rowsPerPage}
            onChange={(v) =>
              setRowsPerPage(typeof v === 'number' && v > 0 ? v : null)
            }
          />
        </Space>
        <div style={{ display: 'flex', gap: 8, marginLeft: 'auto' }}>
          <Button
            icon={<ReloadOutlined />}
            onClick={handleRefresh}
            size="small"
            loading={generateFullReportResult.loading}
          >
            Refresh
          </Button>
          <Button icon={<PrinterOutlined />} onClick={handlePrint} size="small">
            Print
          </Button>
          <ExportFullReportPdfButton
            data={reportData}
            groupByConfig={groupByConfig}
            rowsPerPage={rowsPerPage ?? undefined}
          />
        </div>
      </div>

      {/* Body */}
      <div
        style={{ flex: 1, overflow: 'auto', padding: '16px 24px' }}
        id="full-report-viewer-body"
      >
        {truncated && (
          <Alert
            className="mb-3"
            type="warning"
            showIcon
            message="Result set truncated"
            description={`Showing the first ${reportData.rowCount.toLocaleString()} rows. The underlying query returned more, but the Full Report cap (MAX_FULL_REPORT_ROWS) was reached.`}
          />
        )}
        <FullReportRenderer
          id="full-report-viewer-renderer-root"
          data={reportData}
          groupByConfig={groupByConfig}
          rowsPerPage={rowsPerPage ?? undefined}
        />
      </div>

      <style>{`
        @media print {
          /* Same visibility-only print strategy used by Dash Reports —
             hide everything, then lift the report body so it fills the
             page without sidebar / toolbar artefacts. */
          @page { margin: 0.5in; }
          html, body { background: #ffffff !important; margin: 0 !important; }
          body * { visibility: hidden !important; }
          #full-report-viewer-body, #full-report-viewer-body * { visibility: visible !important; }
          #full-report-viewer-body {
            position: absolute !important;
            top: 0 !important;
            left: 0 !important;
            right: 0 !important;
            overflow: visible !important;
            padding: 0 !important;
          }
        }
      `}</style>
    </div>
  );
}
