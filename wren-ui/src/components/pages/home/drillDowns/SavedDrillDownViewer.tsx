// SavedDrillDownViewer — opens a previously saved Drill Down.
//
// On mount:
//   1. Restores the SAVED pivotConfig + drillStack directly into a
//      FINISHED drill_down_detail via `restoreThreadResponseDrillDown`
//      (pure DB write — NO LLM call; opening a saved view used to re-run
//      the pivot-suggestion pipeline only to throw its output away).
//   2. Fetches all records via `fullRecords` (shares server-side row
//      cache with Full Report — same SQL runs once).
//   3. Renders DrillDownView with the saved config.

import { useEffect, useMemo, useRef, useState } from 'react';
import { useMutation } from '@apollo/client';
import { Alert, message, Skeleton, Spin, Typography } from 'antd';
import {
  useFullRecordsMutation,
  useThreadResponseQuery,
} from '@/apollo/client/graphql/home.generated';
import {
  RESTORE_THREAD_RESPONSE_DRILL_DOWN,
  ADJUST_THREAD_RESPONSE_DRILL_DOWN,
  UPDATE_THREAD_RESPONSE_DRILL_DOWN_CONFIG,
} from '@/apollo/client/graphql/drillDown';
import DrillDownView from '@/components/drillDown/DrillDownView';
import {
  applyDrillStack,
  buildPivotCsv,
  deriveDateParts,
  downloadCsv,
  resolvePivotConfig,
  rowsToObjects,
  type DrillDownDetail,
  type DrillDownPivotConfig,
  type DrillStackEntry,
} from '@/components/drillDown/drillDownUtils';
import { aggregateForPivotSheet } from '@/components/report/pivotUtils';

// Display-only hint for the "Fetching records…" label (server cap is
// MAX_FULL_REPORT_ROWS, default 25000). Opening a saved drill-down
// restores the saved pivot config (no AI call) then re-fetches rows.
const DRILL_DOWN_MAX_ROWS_HINT = (() => {
  const raw = process.env.NEXT_PUBLIC_FULL_REPORT_MAX_ROWS;
  const n = raw ? Number(raw) : NaN;
  return Number.isFinite(n) && n > 0 ? Math.floor(n) : 25_000;
})();

interface Props {
  // Loose shape — saved drill-down comes from the SavedDrillDowns query.
  // Typed strictly once `yarn generate-gql` regenerates the fragment.
  savedDrillDown: {
    id: number;
    name: string;
    threadResponseId: number;
    pivotConfig: DrillDownPivotConfig;
    drillStack?: DrillStackEntry[] | null;
    rowsPerPage?: number | null;
  };
}

export default function SavedDrillDownViewer({ savedDrillDown }: Props) {
  // Pull the thread response (for question/SQL context); the restored
  // detail below is the source of truth for the pivot config.
  const { data: threadResponseData } = useThreadResponseQuery({
    variables: { responseId: savedDrillDown.threadResponseId },
    fetchPolicy: 'cache-and-network',
  });
  const threadResponse = threadResponseData?.threadResponse;

  // Records fetch (server-side cache shared with Full Report).
  const [fullRecords, fullRecordsResult] = useFullRecordsMutation({
    onError: (err) => {
      console.error(err);
      message.error('Failed to fetch records.');
    },
  });

  // Restore the SAVED pivot config into a FINISHED drill_down_detail with
  // NO LLM call. Holds the returned detail in local state so rendering does
  // not depend on the thread-response query winning a cache race.
  const [restoreDrillDown, restoreDrillDownResult] = useMutation(
    RESTORE_THREAD_RESPONSE_DRILL_DOWN,
    {
      onError: (err) => {
        console.error(err);
        message.error('Failed to open saved drill-down.');
      },
    },
  );
  const [restoredDetail, setRestoredDetail] = useState<DrillDownDetail | null>(
    null,
  );

  const drillDownDetail: DrillDownDetail | null =
    restoredDetail ||
    ((threadResponse as any)?.drillDownDetail as DrillDownDetail | null) ||
    null;
  const status: string | undefined = drillDownDetail?.status;
  const isFinished = status === 'FINISHED';

  const [adjustDrillDown, adjustDrillDownResult] = useMutation(
    ADJUST_THREAD_RESPONSE_DRILL_DOWN,
    { onError: (err) => console.error(err) },
  );

  const [updateDrillDownConfig] = useMutation(
    UPDATE_THREAD_RESPONSE_DRILL_DOWN_CONFIG,
    { onError: (err) => console.error(err) },
  );

  const triggeredRef = useRef<number | null>(null);
  useEffect(() => {
    if (triggeredRef.current === savedDrillDown.threadResponseId) return;
    triggeredRef.current = savedDrillDown.threadResponseId;
    (async () => {
      const res = await restoreDrillDown({
        variables: {
          responseId: savedDrillDown.threadResponseId,
          pivotConfig: savedDrillDown.pivotConfig,
          drillStack: savedDrillDown.drillStack ?? [],
        },
      });
      const detail = (res.data as any)?.restoreThreadResponseDrillDown
        ?.drillDownDetail;
      if (detail) setRestoredDetail(detail as DrillDownDetail);
      // Fetch rows in parallel — hits the shared full-report row cache.
      fullRecords({
        variables: { responseId: savedDrillDown.threadResponseId },
      });
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [savedDrillDown.threadResponseId]);

  // Resolve records payload.
  const recordsPayload = fullRecordsResult.data?.fullRecords;
  const { columns, rows } = useMemo(() => {
    if (!recordsPayload)
      return {
        columns: [] as Array<{ name: string; type?: string }>,
        rows: [] as any[][],
      };
    const rawCols = (recordsPayload as any).columns || [];
    const cols = rawCols.map((c: any) =>
      typeof c === 'string'
        ? { name: c, type: '' }
        : { name: c.name, type: c.type || '' },
    );
    const rs: any[][] = (recordsPayload as any).data || [];
    return { columns: cols, rows: rs };
  }, [recordsPayload]);

  // Handlers
  const handleAdjust = (
    hint: string,
    priorPivotConfig: DrillDownPivotConfig,
  ) => {
    adjustDrillDown({
      variables: {
        responseId: savedDrillDown.threadResponseId,
        data: { hint, priorPivotConfig },
      },
    });
  };
  const handleUpdateConfig = (
    pivotConfig: DrillDownPivotConfig,
    drillStack: DrillStackEntry[],
  ) => {
    updateDrillDownConfig({
      variables: {
        responseId: savedDrillDown.threadResponseId,
        pivotConfig,
        drillStack,
      },
    });
  };
  const handleExportCsv = () => {
    const pivot = resolvePivotConfig(drillDownDetail);
    if (!pivot || !columns.length || !rows.length) return;
    const { rows: augRows } = deriveDateParts(
      columns,
      rowsToObjects(columns, rows),
    );
    const filtered = applyDrillStack(augRows, drillDownDetail?.drillStack);
    const aggregated = aggregateForPivotSheet(filtered, pivot);
    const csv = buildPivotCsv(aggregated, pivot);
    // Use the saved drill-down's name in the filename so the user can
    // easily identify the export downstream.
    const safeName = savedDrillDown.name.replace(/[^a-z0-9_-]+/gi, '_');
    downloadCsv(`${safeName || 'drill-down'}-${Date.now()}.csv`, csv);
  };

  // Loading / error states
  if (status === 'FAILED') {
    const msg =
      (drillDownDetail?.error as any)?.message ||
      'Drill Down generation failed.';
    return (
      <div className="p-6">
        <Alert
          message="Drill Down failed"
          description={msg}
          type="error"
          showIcon
        />
      </div>
    );
  }

  const loadingRecords = fullRecordsResult.loading;
  const restoring = restoreDrillDownResult.loading;
  if (loadingRecords || restoring || !isFinished || !drillDownDetail) {
    // Phase-aware feedback so a saved drill-down doesn't sit blank during
    // its reload. Opening restores the saved pivot config (no AI call),
    // then fetches up to MAX_FULL_REPORT_ROWS rows.
    const phaseLabel = loadingRecords
      ? `Fetching records (up to ${DRILL_DOWN_MAX_ROWS_HINT.toLocaleString()})…`
      : 'Restoring saved layout…';
    return (
      <div className="p-6" style={{ flex: 1 }}>
        <Typography.Title level={5} style={{ marginTop: 0 }}>
          {savedDrillDown.name}
        </Typography.Title>
        <div
          className="d-flex align-center gray-7"
          style={{ marginBottom: 12 }}
        >
          <Spin size="small" />
          <span style={{ marginLeft: 8 }}>{phaseLabel}</span>
        </div>
        <Skeleton active paragraph={{ rows: 6 }} title={false} />
      </div>
    );
  }

  if (!columns.length || !rows.length) {
    return (
      <div className="p-6">
        <Alert
          message="No data available"
          description="The underlying query returned no rows."
          type="info"
          showIcon
        />
      </div>
    );
  }

  return (
    <div className="p-6" style={{ flex: 1, overflow: 'auto' }}>
      <DrillDownView
        threadResponseId={savedDrillDown.threadResponseId}
        detail={drillDownDetail}
        columns={columns}
        rows={rows}
        refineLoading={adjustDrillDownResult.loading}
        onAdjust={handleAdjust}
        onUpdateConfig={handleUpdateConfig}
        onExportCsv={handleExportCsv}
      />
    </div>
  );
}
