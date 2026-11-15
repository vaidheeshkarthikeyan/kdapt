// FullReportAnswer — the "Full Report" tab.
//
// 1. On mount, kicks off `generateThreadResponseFullReport` first. Server-
//    side that mutation fetches the full row set (capped at
//    MAX_FULL_REPORT_ROWS), populates an in-memory cache, and POSTs to
//    /v1/full-reports.
// 2. Once that mutation returns, calls `fullRecords` — which the server
//    answers from the same cache, so the underlying SQL only runs ONCE.
// 3. The home page's threadResponse poller picks up status changes and
//    feeds the updated `fullReportDetail` back through props. We render
//    the structured answer + paginated multi-page records table via
//    FullReportRenderer once the AI finishes.

import dynamic from 'next/dynamic';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/router';
import { Alert, Button, InputNumber, Skeleton, Space, Typography } from 'antd';
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import { Path } from '@/utils/enum';
import { Props as AnswerResultProps } from '@/components/pages/home/promptThread/AnswerResult';
import {
  useCountRecordsMutation,
  useFullRecordsMutation,
} from '@/apollo/client/graphql/home.generated';
import usePromptThreadStore, {
  useThreadAccess,
} from '@/components/pages/home/promptThread/store';
import ElapsedStatus from '@/components/report/ElapsedStatus';
import FullReportRenderer from '@/components/report/full/FullReportRenderer';
import GroupByPicker from '@/components/report/full/GroupByPicker';
import SaveFullReportModal from '@/components/pages/home/fullReports/SaveFullReportModal';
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

// Pipeline finalized states.
const FINISHED_STATUSES = new Set(['FINISHED', 'FAILED', 'STOPPED']);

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

function suggestedToConfig(s?: SuggestedGroupings | null): GroupByConfig {
  if (!s) return { groupBy: [], subtotalColumns: [] };
  const ordered = [s.primary, s.secondary].filter(
    (x): x is string => typeof x === 'string' && x.length > 0,
  );
  return {
    groupBy: ordered,
    subtotalColumns: Array.isArray(s.subtotal_columns)
      ? s.subtotal_columns
      : [],
  };
}

// Display-only fallback for the upper-bound shown in the "Fetching…"
// label. The server-side cap is `MAX_FULL_REPORT_ROWS` (default 25000);
// keep this in sync if you change that env var.
const FULL_REPORT_MAX_ROWS_HINT = (() => {
  const raw = process.env.NEXT_PUBLIC_FULL_REPORT_MAX_ROWS;
  const n = raw ? Number(raw) : NaN;
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 25_000;
})();

export default function FullReportAnswer({
  threadResponse,
}: AnswerResultProps) {
  const fullReportDetail = (threadResponse as any).fullReportDetail || null;
  const status: string | undefined = fullReportDetail?.status;
  const isFinished = status === 'FINISHED';
  const isFinalized = status && FINISHED_STATUSES.has(status);
  const truncated: boolean = !!fullReportDetail?.truncated;

  const [fullRecords, fullRecordsResult] = useFullRecordsMutation({
    onError: (err) => console.error(err),
  });
  const [countRecords, countRecordsResult] = useCountRecordsMutation({
    onError: (err) => console.error(err),
  });
  const progressTarget: number | null =
    (countRecordsResult.data?.countRecords as any)?.count ?? null;

  const { onGenerateFullReportAnswer } = usePromptThreadStore();
  const [generationStarted, setGenerationStarted] = useState(false);
  // Tracks "have we already issued the fullRecords mutation for this
  // response?" — prevents firing it on every effect tick while the AI
  // pipeline is still in progress.
  const recordsRequestedRef = useRef<number | null>(null);

  // Sequenced startup. First the server-side AI mutation (which fetches
  // and caches the rows). Then the records-table fetch — which hits the
  // SAME cache, so the underlying SQL only runs once per tab-open. We
  // also fire the COUNT(*) preflight in parallel so the progress bar has
  // a target as soon as it lands.
  useEffect(() => {
    let cancelled = false;
    countRecords({ variables: { responseId: threadResponse.id } });
    (async () => {
      if (!fullReportDetail && !generationStarted) {
        setGenerationStarted(true);
        await onGenerateFullReportAnswer(threadResponse.id);
        if (cancelled) return;
      }
      // Only request records once per response id. The AI status polling
      // is handled by the home page's threadResponse poller; we don't
      // need to refire fullRecords on every status tick.
      if (recordsRequestedRef.current !== threadResponse.id) {
        recordsRequestedRef.current = threadResponse.id;
        fullRecords({ variables: { responseId: threadResponse.id } });
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [threadResponse.id]);

  // Resolve the records payload into typed columns + rows.
  const recordsPayload = fullRecordsResult.data?.fullRecords;
  const { columns, rows, recordsTruncated } = useMemo(() => {
    if (!recordsPayload)
      return {
        columns: [] as ColumnMeta[],
        rows: [] as any[][],
        recordsTruncated: false,
      };
    const rawCols = (recordsPayload as any).columns || [];
    const cols: ColumnMeta[] = rawCols.map((c: any) =>
      typeof c === 'string'
        ? { name: c, type: '' }
        : { name: c.name, type: c.type || '' },
    );
    const rs: any[][] = (recordsPayload as any).data || [];
    const t = !!(recordsPayload as any).truncated;
    return { columns: cols, rows: rs, recordsTruncated: t };
  }, [recordsPayload]);

  const aiAnswer: StructuredAnswer =
    fullReportDetail?.structuredAnswer || EMPTY_ANSWER;
  const aiGroupings: SuggestedGroupings =
    fullReportDetail?.suggestedGroupings || EMPTY_GROUPINGS;

  // User-editable grouping config; seeded from the AI's suggestion when it
  // first arrives, but never overwrites the user's manual edits afterwards.
  const [groupByConfig, setGroupByConfig] = useState<GroupByConfig | null>(
    null,
  );
  // User-controlled rows-per-page. Drives both the on-screen pagination
  // and the PDF render; null = use each renderer's default (40 / 25).
  const [rowsPerPage, setRowsPerPage] = useState<number | null>(null);

  // Save-to-Full-Reports modal state.
  const router = useRouter();
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const { canAnalyze } = useThreadAccess();
  const fullReportsPageEnabled =
    process.env.NEXT_PUBLIC_FULL_REPORTS_PAGE_ENABLED === 'true';
  useEffect(() => {
    if (groupByConfig === null && isFinished) {
      setGroupByConfig(suggestedToConfig(aiGroupings));
    }
  }, [isFinished, aiGroupings, groupByConfig]);

  const reportData: FullReportData | null = useMemo(() => {
    if (!isFinished || !columns.length) return null;
    return {
      question: threadResponse.question || '',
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
  ]);

  // ── Loading + error states ──────────────────────────────────────────

  const loadingRecords = fullRecordsResult.loading;
  // Phase: "fetching" until the server has counted/cached rows
  // (rowCount lands as soon as the server-side fetch finishes), then
  // "generating" until the AI pipeline finalizes.
  const phase: 'fetching' | 'generating' =
    !fullReportDetail?.rowCount && (loadingRecords || generationStarted)
      ? 'fetching'
      : 'generating';

  if (status === 'FAILED') {
    const msg =
      (fullReportDetail?.error as any)?.message ||
      'Full report generation failed.';
    return (
      <div className="p-6">
        <Alert
          message="Full report failed"
          description={msg}
          type="error"
          showIcon
        />
      </div>
    );
  }

  if (loadingRecords || (generationStarted && !isFinalized) || !isFinished) {
    const total = fullReportDetail?.rowCount ?? null;
    // Pass progressTarget in BOTH phases so the bar holds at 100%
    // through the generating phase instead of disappearing. Prefer the
    // realized rowCount once it's available — that's the truth.
    const effectiveTarget = total ?? progressTarget;
    return (
      <div className="p-6">
        <Skeleton active paragraph={{ rows: 8 }} title={false} />
        <ElapsedStatus
          running
          label={
            phase === 'fetching'
              ? 'Fetching records…'
              : 'Generating structured report…'
          }
          maxRows={
            phase === 'fetching' && effectiveTarget == null
              ? FULL_REPORT_MAX_ROWS_HINT
              : undefined
          }
          progressTarget={effectiveTarget}
          actualRows={phase === 'generating' ? total : null}
        />
      </div>
    );
  }

  if (!reportData) {
    return (
      <div className="p-6">
        <Alert
          message="No data available"
          description="Run a query that returns rows to generate a full report."
          type="info"
          showIcon
        />
      </div>
    );
  }

  const config = groupByConfig ?? suggestedToConfig(aiGroupings);
  // Either source of truth for "the dataset was capped" trips the banner.
  // Server sends the same flag from both mutations, but we OR them just
  // in case one response is stale.
  const showTruncation = truncated || recordsTruncated;

  return (
    <div className="p-6">
      {showTruncation && (
        <Alert
          className="mb-3"
          type="warning"
          showIcon
          message="Result set truncated"
          description={`Showing the first ${reportData.rowCount.toLocaleString()} rows. The underlying query returned more, but the Full Report cap (MAX_FULL_REPORT_ROWS) was reached. Refine the SQL or raise the cap to include the rest.`}
        />
      )}

      <Space
        wrap
        className="mb-4"
        style={{ width: '100%', justifyContent: 'space-between' }}
      >
        <Space wrap size="small" align="center">
          <GroupByPicker
            columns={columns}
            config={config}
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
        <Space size="small">
          {fullReportsPageEnabled && canAnalyze && (
            <Button
              icon={<SaveOutlined />}
              size="small"
              onClick={() => setSaveModalOpen(true)}
            >
              Save to Full Reports
            </Button>
          )}
          <ExportFullReportPdfButton
            data={reportData}
            groupByConfig={config}
            rowsPerPage={rowsPerPage ?? undefined}
          />
        </Space>
      </Space>

      <FullReportRenderer
        id="full-report-renderer-root"
        data={reportData}
        groupByConfig={config}
        rowsPerPage={rowsPerPage ?? undefined}
      />

      {fullReportsPageEnabled && (
        <SaveFullReportModal
          open={saveModalOpen}
          threadResponseId={threadResponse.id}
          groupByConfig={config}
          rowsPerPage={rowsPerPage}
          onClose={() => setSaveModalOpen(false)}
          onSaved={(savedFullReportId) => {
            setSaveModalOpen(false);
            router.push(`${Path.HomeFullReports}?id=${savedFullReportId}`);
          }}
        />
      )}
    </div>
  );
}
