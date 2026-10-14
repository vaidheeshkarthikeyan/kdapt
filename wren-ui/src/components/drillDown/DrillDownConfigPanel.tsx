// Manual pivot config editor. Rows are an ordered list (outer → inner)
// with move-up/down + remove controls so the user can re-order the tree
// hierarchy without delete-and-re-add. Cols + Values use multi-selects.
// Pre-populated from the AI's suggested layout; users can override and
// Reset back. Calls onChange with the new config; the parent debounces
// persistence to the updateThreadResponseDrillDownConfig mutation.

import { useMemo } from 'react';
import {
  Button,
  Card,
  Input,
  Select,
  Space,
  Tooltip,
  Typography,
  Switch,
} from 'antd';
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import ArrowUpOutlined from '@ant-design/icons/ArrowUpOutlined';
import ArrowDownOutlined from '@ant-design/icons/ArrowDownOutlined';
import type {
  DrillDownAggregationFn,
  DrillDownPivotConfig,
  DrillDownPivotValue,
} from './drillDownUtils';

const { Text } = Typography;

// Keep in sync with prompts/generation/pivot_suggestion_system.txt and
// wren-ai-service/src/pipelines/generation/pivot_suggestion.py
// (PIVOT_AGGREGATIONS). Server-side validator silently downgrades any
// other value to "sum".
const AGGREGATION_OPTIONS: Array<{
  value: DrillDownAggregationFn;
  label: string;
}> = [
  { value: 'sum', label: 'Sum' },
  { value: 'avg', label: 'Average' },
  { value: 'min', label: 'Min' },
  { value: 'max', label: 'Max' },
  { value: 'count', label: 'Count' },
  { value: 'countDistinct', label: 'Count distinct' },
];

const NUMERIC_TYPE_TOKENS = [
  'int',
  'uint',
  'float',
  'double',
  'decimal',
  'numeric',
  'number',
  'real',
  'long',
  'short',
  'byte',
];

function isNumericType(t?: string): boolean {
  if (!t) return false;
  const lower = t.toLowerCase();
  return NUMERIC_TYPE_TOKENS.some((tok) => lower.includes(tok));
}

export interface DrillDownConfigPanelProps {
  pivotConfig: DrillDownPivotConfig;
  // Used to surface the AI's first suggestion as a "Reset" target. If
  // omitted, Reset is hidden.
  suggestedPivotConfig?: DrillDownPivotConfig | null;
  columns: Array<{ name: string; type?: string }>;
  onChange: (next: DrillDownPivotConfig) => void;
}

export function DrillDownConfigPanel({
  pivotConfig,
  suggestedPivotConfig,
  columns,
  onChange,
}: DrillDownConfigPanelProps) {
  const usedFields = useMemo(() => {
    const s = new Set<string>();
    pivotConfig.rows.forEach((f) => s.add(f));
    pivotConfig.cols.forEach((f) => s.add(f));
    pivotConfig.values.forEach((v) => s.add(v.field));
    return s;
  }, [pivotConfig]);

  const allColumnOptions = useMemo(
    () => columns.map((c) => ({ label: c.name, value: c.name })),
    [columns],
  );

  // For the Values measure picker we only offer numeric columns by
  // default — non-numerics are still selectable but warn the user that
  // aggregations like sum/avg won't make sense.
  const numericColumnOptions = useMemo(
    () =>
      columns
        .filter((c) => isNumericType(c.type))
        .map((c) => ({ label: c.name, value: c.name })),
    [columns],
  );

  const update = (patch: Partial<DrillDownPivotConfig>) => {
    onChange({
      ...pivotConfig,
      ...patch,
      totals: { ...(pivotConfig.totals ?? {}), ...(patch.totals ?? {}) },
    });
  };

  const setValues = (values: DrillDownPivotValue[]) => update({ values });

  // ── Ordered Rows editor (outer → inner) ─────────────────────────────
  const setRows = (rows: string[]) => update({ rows });

  const moveRow = (from: number, to: number) => {
    if (to < 0 || to >= pivotConfig.rows.length) return;
    const next = [...pivotConfig.rows];
    const [moved] = next.splice(from, 1);
    next.splice(to, 0, moved);
    setRows(next);
  };

  const removeRow = (idx: number) =>
    setRows(pivotConfig.rows.filter((_, i) => i !== idx));

  const addRow = (field: string) => {
    if (!field || pivotConfig.rows.includes(field)) return;
    setRows([...pivotConfig.rows, field]);
  };

  // Columns selectable as a new row dim: anything not already a row.
  const addRowOptions = useMemo(
    () =>
      allColumnOptions.filter((o) => !pivotConfig.rows.includes(o.value)),
    [allColumnOptions, pivotConfig.rows],
  );

  const addValue = () => {
    // Pick the first numeric column not already used as a measure.
    const taken = new Set(pivotConfig.values.map((v) => v.field));
    const next =
      numericColumnOptions.find((c) => !taken.has(c.value))?.value ??
      allColumnOptions.find((c) => !usedFields.has(c.value))?.value;
    if (!next) return;
    setValues([...pivotConfig.values, { field: next, aggregation: 'sum' }]);
  };

  return (
    <Card
      size="small"
      title={<Text strong>Pivot configuration</Text>}
      style={{ marginBottom: 12 }}
      extra={
        suggestedPivotConfig ? (
          <Tooltip title="Restore the AI's original suggestion">
            <Button
              size="small"
              type="text"
              icon={<ReloadOutlined />}
              onClick={() => onChange(suggestedPivotConfig)}
            >
              Reset to AI
            </Button>
          </Tooltip>
        ) : null
      }
      bodyStyle={{ padding: 12 }}
    >
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        {/* Rows — ordered list (outer → inner) with move/remove */}
        <div>
          <Text type="secondary" style={{ display: 'block', marginBottom: 4 }}>
            Rows (group by, outer → inner)
          </Text>
          <Space direction="vertical" size={4} style={{ width: '100%' }}>
            {pivotConfig.rows.map((field, idx) => (
              <Space.Compact key={field} style={{ width: '100%' }}>
                <Input
                  readOnly
                  value={field}
                  prefix={
                    <Text type="secondary" style={{ fontSize: 12 }}>
                      {idx + 1}.
                    </Text>
                  }
                  style={{ flex: 1 }}
                />
                <Tooltip title="Move up (outer)">
                  <Button
                    icon={<ArrowUpOutlined />}
                    disabled={idx === 0}
                    onClick={() => moveRow(idx, idx - 1)}
                  />
                </Tooltip>
                <Tooltip title="Move down (inner)">
                  <Button
                    icon={<ArrowDownOutlined />}
                    disabled={idx === pivotConfig.rows.length - 1}
                    onClick={() => moveRow(idx, idx + 1)}
                  />
                </Tooltip>
                <Tooltip title="Remove">
                  <Button
                    icon={<DeleteOutlined />}
                    onClick={() => removeRow(idx)}
                  />
                </Tooltip>
              </Space.Compact>
            ))}
            <Select
              showSearch
              value={null}
              options={addRowOptions}
              onChange={(field) => addRow(field as string)}
              style={{ width: '100%' }}
              placeholder={
                pivotConfig.rows.length === 0
                  ? 'Pick at least one row dimension…'
                  : 'Add another row dimension…'
              }
              optionFilterProp="label"
            />
          </Space>
        </div>

        {/* Cols */}
        <div>
          <Text type="secondary" style={{ display: 'block', marginBottom: 4 }}>
            Columns (cross-tab — keep low-cardinality, max ~12 distinct
            values)
          </Text>
          <Select
            mode="multiple"
            value={pivotConfig.cols}
            options={allColumnOptions}
            onChange={(v) => update({ cols: v })}
            style={{ width: '100%' }}
            placeholder="Optional — pivot across these"
            allowClear
          />
        </div>

        {/* Values */}
        <div>
          <Text type="secondary" style={{ display: 'block', marginBottom: 4 }}>
            Values (measures)
          </Text>
          <Space direction="vertical" size={6} style={{ width: '100%' }}>
            {pivotConfig.values.map((v, idx) => (
              <Space.Compact key={`${v.field}-${idx}`} style={{ width: '100%' }}>
                <Select
                  style={{ flex: 1 }}
                  value={v.field}
                  options={
                    numericColumnOptions.length > 0
                      ? numericColumnOptions
                      : allColumnOptions
                  }
                  onChange={(field) => {
                    const next = [...pivotConfig.values];
                    next[idx] = { ...next[idx], field };
                    setValues(next);
                  }}
                />
                <Select
                  style={{ width: 160 }}
                  value={v.aggregation}
                  options={AGGREGATION_OPTIONS}
                  onChange={(aggregation) => {
                    const next = [...pivotConfig.values];
                    next[idx] = { ...next[idx], aggregation };
                    setValues(next);
                  }}
                />
                <Button
                  type="text"
                  icon={<DeleteOutlined />}
                  onClick={() => {
                    setValues(pivotConfig.values.filter((_, i) => i !== idx));
                  }}
                  disabled={pivotConfig.values.length <= 1}
                />
              </Space.Compact>
            ))}
            <Button
              type="dashed"
              icon={<PlusOutlined />}
              onClick={addValue}
              style={{ width: '100%' }}
              disabled={pivotConfig.values.length >= columns.length}
            >
              Add measure
            </Button>
          </Space>
        </div>

        {/* Totals */}
        <div>
          <Text type="secondary" style={{ display: 'block', marginBottom: 4 }}>
            Totals
          </Text>
          <Space wrap size={12}>
            <span>
              <Switch
                size="small"
                checked={!!pivotConfig.totals?.rowGrandTotals}
                onChange={(v) => update({ totals: { rowGrandTotals: v } })}
              />{' '}
              Row grand
            </span>
            <span>
              <Switch
                size="small"
                checked={!!pivotConfig.totals?.rowSubTotals}
                onChange={(v) => update({ totals: { rowSubTotals: v } })}
              />{' '}
              Row sub
            </span>
            <span>
              <Switch
                size="small"
                checked={!!pivotConfig.totals?.colGrandTotals}
                onChange={(v) => update({ totals: { colGrandTotals: v } })}
              />{' '}
              Col grand
            </span>
            <span>
              <Switch
                size="small"
                checked={!!pivotConfig.totals?.colSubTotals}
                onChange={(v) => update({ totals: { colSubTotals: v } })}
              />{' '}
              Col sub
            </span>
          </Space>
        </div>
      </Space>
    </Card>
  );
}

export default DrillDownConfigPanel;
