// Orchestrator for the Drill Down feature. Composes:
//   - DrillDownReasoningCard (AI rationale)
//   - DrillDownBreadcrumb (drill stack navigation)
//   - DrillDownConfigPanel (manual rows/cols/values editor)
//   - DrillDownPivotSheet (S2 pivot rendering + drill click)
//   - DrillDownRefineInput (free-form AI refinement)
//
// Owns:
//   - Local optimistic copy of pivotConfig + drillStack (so config edits
//     and drill clicks feel instant; the parent persists asynchronously).
//   - Debounced persistence via onUpdateConfig so we don't spam the
//     updateThreadResponseDrillDownConfig mutation on every Select tick.
//   - Conversion of `rows` (array-of-arrays from fullRecords) +
//     `drillStack` -> the filtered row-objects fed to the pivot sheet.

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Button, Card, Segmented, Space, Tooltip, Typography } from 'antd';
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import DownloadOutlined from '@ant-design/icons/DownloadOutlined';
import ApartmentOutlined from '@ant-design/icons/ApartmentOutlined';
import TableOutlined from '@ant-design/icons/TableOutlined';
import { DrillDownPivotSheet } from './DrillDownPivotSheet';
import { DrillDownConfigPanel } from './DrillDownConfigPanel';
import { DrillDownBreadcrumb } from './DrillDownBreadcrumb';
import { DrillDownRefineInput } from './DrillDownRefineInput';
import { DrillDownReasoningCard } from './DrillDownReasoningCard';
import {
  applyDrillStack,
  DEFAULT_ROWS_PER_PAGE,
  deriveDateParts,
  popDrillStackTo,
  pushDrillStack,
  resolvePivotConfig,
  rowsToObjects,
  type DrillDownDetail,
  type DrillDownPivotConfig,
  type DrillStackEntry,
} from './drillDownUtils';

const { Text } = Typography;

export interface DrillDownViewProps {
  threadResponseId: number;
  detail: DrillDownDetail;
  columns: Array<{ name: string; type?: string }>;
  // Row data already fetched by the parent (array-of-arrays shape from
  // fullRecords). Drill-stack filtering and pivoting happen client-side
  // here so the user never waits on the network during exploration.
  rows: any[][];
  refineLoading?: boolean;
  // AI refine: free-form hint -> calls adjustThreadResponseDrillDown.
  // Omitted when the user may not change this thread (refine box hidden).
  onAdjust?: (hint: string, priorPivotConfig: DrillDownPivotConfig) => void;
  // Pure DB persistence: stash the user's current pivotConfig + drillStack
  // on thread_response.drill_down_detail so a page refresh restores
  // exactly where they were.
  onUpdateConfig: (
    pivotConfig: DrillDownPivotConfig,
    drillStack: DrillStackEntry[],
  ) => void;
  // Optional CSV export of the current drilled+pivoted view.
  onExportCsv?: () => void;
  // Optional "Save to Drill Downs" trigger; parent owns the modal.
  onSaveAs?: () => void;
}

// Persistence debounce: ~600ms felt right in informal testing —
// long enough that a quick edit burst lands as one write, short enough
// that a refresh-after-tweaking still finds the latest state.
const PERSIST_DEBOUNCE_MS = 600;

export function DrillDownView({
  threadResponseId: _threadResponseId,
  detail,
  columns,
  rows,
  refineLoading = false,
  onAdjust,
  onUpdateConfig,
  onExportCsv,
  onSaveAs,
}: DrillDownViewProps) {
  // Hydrate local state from the persisted detail. The background
  // tracker seeds pivotConfig from suggestedPivotConfig on first
  // FINISHED, so this is usually populated by the time we mount.
  const initialPivot = resolvePivotConfig(detail);
  const initialStack = detail.drillStack ?? [];

  const [pivotConfig, setPivotConfig] = useState<DrillDownPivotConfig | null>(
    initialPivot,
  );
  const [drillStack, setDrillStack] = useState<DrillStackEntry[]>(initialStack);

  // When the server detail changes (e.g. an AI refinement finished), sync
  // local state — but only if the incoming pivot/stack actually differs.
  // Direct reference comparison would re-sync on every poll tick because
  // each Apollo result is a fresh object; deep-equal here is overkill
  // since the JSONB column round-trips identically when unchanged.
  const lastSyncedQueryId = useRef<string | null | undefined>(detail.queryId);
  useEffect(() => {
    if (detail.queryId !== lastSyncedQueryId.current) {
      lastSyncedQueryId.current = detail.queryId;
      setPivotConfig(resolvePivotConfig(detail));
      // Preserve the user's drillStack across an AI refinement — the
      // refined config is layout-only and should still apply to the
      // currently drilled slice.
    }
  }, [detail]);

  // Debounced persistence. Each setPivotConfig / setDrillStack schedules
  // a write; rapid edits coalesce.
  const persistTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const persistRef = useRef(onUpdateConfig);
  persistRef.current = onUpdateConfig;
  const schedulePersist = useCallback(
    (cfg: DrillDownPivotConfig, stack: DrillStackEntry[]) => {
      if (persistTimer.current) clearTimeout(persistTimer.current);
      persistTimer.current = setTimeout(() => {
        persistRef.current(cfg, stack);
      }, PERSIST_DEBOUNCE_MS);
    },
    [],
  );
  useEffect(
    () => () => {
      if (persistTimer.current) clearTimeout(persistTimer.current);
    },
    [],
  );

  const handleConfigChange = useCallback(
    (next: DrillDownPivotConfig) => {
      setPivotConfig(next);
      schedulePersist(next, drillStack);
    },
    [drillStack, schedulePersist],
  );

  const handleDrillInto = useCallback(
    (entry: DrillStackEntry) => {
      if (!pivotConfig) return;
      const nextStack = pushDrillStack(drillStack, entry);
      setDrillStack(nextStack);
      schedulePersist(pivotConfig, nextStack);
    },
    [pivotConfig, drillStack, schedulePersist],
  );

  const handlePopTo = useCallback(
    (targetLength: number) => {
      if (!pivotConfig) return;
      const nextStack = popDrillStackTo(drillStack, targetLength);
      setDrillStack(nextStack);
      schedulePersist(pivotConfig, nextStack);
    },
    [pivotConfig, drillStack, schedulePersist],
  );

  const handleRefine = useCallback(
    (hint: string) => {
      if (!pivotConfig) return;
      onAdjust?.(hint, pivotConfig);
    },
    [pivotConfig, onAdjust],
  );

  // Convert array-of-arrays to objects, then augment with Year/Quarter/
  // Month columns for any date/datetime field so the user can build a
  // date hierarchy in the Rows picker. applyDrillStack filters before the
  // pivot math runs.
  const { columns: augColumns, rows: augRows } = useMemo(() => {
    const objs = rowsToObjects(columns, rows);
    return deriveDateParts(columns, objs);
  }, [columns, rows]);
  const filteredRows = useMemo(
    () => applyDrillStack(augRows, drillStack),
    [augRows, drillStack],
  );

  // Grid vs Tree (collapsible row hierarchy). Default: tree once there are
  // ≥2 row dimensions (so a date hierarchy or any multi-level pivot is
  // expand/collapse-able); flat grid for single-dimension pivots. The user
  // can override via the toggle; null = follow the auto rule.
  const [hierarchyOverride, setHierarchyOverride] = useState<
    'grid' | 'tree' | null
  >(null);
  const effectiveHierarchy: 'grid' | 'tree' =
    hierarchyOverride ??
    ((pivotConfig?.rows?.length ?? 0) >= 2 ? 'tree' : 'grid');

  if (!pivotConfig) {
    return (
      <Card size="small">
        <Text type="secondary">
          No pivot layout available yet. Use the Refine box below to ask the AI
          for one, or fill in the configuration panel manually.
        </Text>
      </Card>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      <DrillDownReasoningCard
        reasoning={detail.reasoning}
        description={detail.description}
      />

      <DrillDownBreadcrumb stack={drillStack} onPopTo={handlePopTo} />

      <Space wrap style={{ width: '100%', justifyContent: 'space-between' }}>
        <Text type="secondary" style={{ fontSize: 12 }}>
          Showing {filteredRows.length.toLocaleString()} row
          {filteredRows.length === 1 ? '' : 's'}
          {drillStack.length > 0
            ? ` (filtered by ${drillStack.length} drill step${drillStack.length === 1 ? '' : 's'})`
            : ''}
          {detail.rowCount && detail.rowCount > augRows.length
            ? ` of ${detail.rowCount.toLocaleString()} total — local cap reached`
            : ''}
        </Text>
        <Space size="small">
          <Tooltip title="Tree shows a collapsible row hierarchy (expand year → quarter → month); Grid is a flat layout.">
            <Segmented
              size="small"
              value={effectiveHierarchy}
              onChange={(v) => setHierarchyOverride(v as 'grid' | 'tree')}
              options={[
                {
                  label: 'Tree',
                  value: 'tree',
                  icon: <ApartmentOutlined />,
                },
                {
                  label: 'Grid',
                  value: 'grid',
                  icon: <TableOutlined />,
                },
              ]}
            />
          </Tooltip>
          {onExportCsv && (
            <Button
              size="small"
              icon={<DownloadOutlined />}
              onClick={onExportCsv}
            >
              Export CSV
            </Button>
          )}
          {onSaveAs && (
            <Button size="small" icon={<SaveOutlined />} onClick={onSaveAs}>
              Save to Drill Downs
            </Button>
          )}
        </Space>
      </Space>

      <DrillDownConfigPanel
        pivotConfig={pivotConfig}
        suggestedPivotConfig={detail.suggestedPivotConfig}
        columns={augColumns}
        onChange={handleConfigChange}
      />

      <DrillDownPivotSheet
        rows={filteredRows}
        columns={augColumns}
        pivotConfig={pivotConfig}
        hierarchyType={effectiveHierarchy}
        onDrillInto={handleDrillInto}
        height={Math.min(640, 320 + DEFAULT_ROWS_PER_PAGE * 4)}
      />

      {onAdjust && (
        <DrillDownRefineInput loading={refineLoading} onSubmit={handleRefine} />
      )}
    </div>
  );
}

export default DrillDownView;
