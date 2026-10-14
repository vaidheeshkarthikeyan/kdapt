import { Component, ReactNode } from 'react';
import {
  Alert,
  Button,
  Collapse,
  Input,
  InputNumber,
  Radio,
  Select,
  Space,
  Switch,
  Typography,
} from 'antd';
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import {
  DataTableAggregationFn,
  DataTableColumnFormat,
  DataTableColumnOverride,
  DataTablePivotConfig,
  DataTablePivotValue,
  DataTableSectionConfig,
  ReportSection,
} from '../types';

interface Props {
  section: ReportSection | null;
  columns?: Array<{ name: string; type?: string }>;
  onChange: (id: string, config: any) => void;
}

class ConfigErrorBoundary extends Component<
  { children: ReactNode; sectionType?: string },
  { error: string | null; stack: string | null }
> {
  state = { error: null as string | null, stack: null as string | null };
  static getDerivedStateFromError(err: Error) {
    return {
      error: `${err.name}: ${err.message}`,
      stack: err.stack || null,
    };
  }
  componentDidCatch(err: Error, info: { componentStack: string }) {
    console.error(`[SectionConfigPanel] crashed on ${this.props.sectionType}`);
    console.error('Error object:', err);
    console.error('Error stack:', err.stack);
    console.error('Component stack:', info.componentStack);
  }
  render() {
    if (this.state.error) {
      return (
        <Alert
          type="error"
          message="Config panel error"
          description={
            <div>
              <div style={{ fontFamily: 'monospace', fontSize: 11 }}>
                {this.state.error}
              </div>
              {this.state.stack && (
                <pre
                  style={{
                    fontSize: 10,
                    maxHeight: 200,
                    overflow: 'auto',
                    marginTop: 8,
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  {this.state.stack}
                </pre>
              )}
            </div>
          }
          showIcon
          style={{ margin: 8 }}
        />
      );
    }
    return this.props.children;
  }
}

export default function SectionConfigPanel(props: Props) {
  if (!props.section) {
    return (
      <div style={{ padding: 16, color: 'var(--gray-6)' }}>
        <Typography.Text type="secondary">
          Select a section to configure it.
        </Typography.Text>
      </div>
    );
  }
  return (
    <ConfigErrorBoundary
      key={props.section.id}
      sectionType={props.section.type}
    >
      <ConfigForm {...props} />
    </ConfigErrorBoundary>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <div
        style={{
          fontSize: 12,
          color: 'var(--gray-7)',
          marginBottom: 4,
        }}
      >
        {label}
      </div>
      {children}
    </div>
  );
}

function ConfigForm({ section, columns, onChange }: Props) {
  if (!section) return null;

  const cfg: any = section.config || {};

  const update = (patch: Record<string, any>) => {
    onChange(section.id, { ...cfg, ...patch });
  };

  const renderFields = () => {
    switch (section.type) {
      case 'HEADING':
        return (
          <>
            <Field label="Text">
              <Input
                value={cfg.text || ''}
                placeholder="{{question}}"
                onChange={(e) => update({ text: e.target.value })}
              />
            </Field>
            <Field label="Level">
              <Select
                value={cfg.level ?? 1}
                style={{ width: '100%' }}
                onChange={(v) => update({ level: v })}
                options={[
                  { value: 1, label: 'H1' },
                  { value: 2, label: 'H2' },
                  { value: 3, label: 'H3' },
                ]}
              />
            </Field>
            <Field label="Color (override)">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  type="color"
                  value={cfg.color || '#1890ff'}
                  onChange={(e) => update({ color: e.target.value })}
                  style={{
                    width: 36,
                    height: 24,
                    border: '1px solid var(--gray-4)',
                    background: 'none',
                    cursor: 'pointer',
                  }}
                />
                <Input
                  value={cfg.color || ''}
                  placeholder="inherit from theme"
                  onChange={(e) => update({ color: e.target.value })}
                  style={{ flex: 1 }}
                />
                {cfg.color && (
                  <a onClick={() => update({ color: undefined })}>clear</a>
                )}
              </div>
            </Field>
            <Field label="Font family (override)">
              <Select
                value={cfg.fontFamily}
                allowClear
                placeholder="inherit from theme"
                style={{ width: '100%' }}
                onChange={(v) => update({ fontFamily: v })}
                options={[
                  { value: 'sans-serif', label: 'Sans-serif' },
                  { value: 'serif', label: 'Serif' },
                  { value: 'mono', label: 'Monospace' },
                  { value: 'inter', label: 'Inter' },
                  { value: 'roboto', label: 'Roboto' },
                  { value: 'arial', label: 'Arial' },
                  { value: 'verdana', label: 'Verdana' },
                  { value: 'georgia', label: 'Georgia' },
                  { value: 'times', label: 'Times New Roman' },
                  { value: 'garamond', label: 'Garamond' },
                ]}
              />
            </Field>
            <Field label="Bold">
              <Switch
                checked={cfg.bold ?? (cfg.level ?? 1) <= 2}
                onChange={(v) => update({ bold: v })}
              />
            </Field>
            <Field label="Italic">
              <Switch
                checked={!!cfg.italic}
                onChange={(v) => update({ italic: v })}
              />
            </Field>
          </>
        );

      case 'AI_ANSWER':
        return (
          <>
            <Field label="Show row count">
              <Switch
                checked={!!cfg.includeRowCount}
                onChange={(v) => update({ includeRowCount: v })}
              />
            </Field>
            <Field label="Max chars (PDF)">
              <InputNumber
                value={cfg.maxChars}
                min={100}
                max={10000}
                onChange={(v) => update({ maxChars: v })}
              />
            </Field>
          </>
        );

      case 'DATA_TABLE':
        return renderDataTableConfig(cfg, update, columns ?? []);

      case 'CHART_ECHARTS':
        return (
          <Field label="Height (px)">
            <InputNumber
              value={cfg.height}
              min={100}
              max={800}
              step={20}
              onChange={(v) => update({ height: v })}
            />
          </Field>
        );

      case 'CHART_VISX': {
        const colOptions = (columns ?? []).map((c) => ({
          label: c.name,
          value: c.name,
        }));
        const seriesStyles = new Set([
          'BAR_GROUPED',
          'BAR_STACKED',
          'LINE_GROUPED',
        ]);
        return (
          <>
            <Field label="Height (px)">
              <InputNumber
                value={cfg.height}
                min={100}
                max={800}
                step={20}
                onChange={(v) => update({ height: v })}
              />
            </Field>
            <Field label="Default style">
              <Select
                value={cfg.defaultStyle || 'BAR'}
                style={{ width: '100%' }}
                onChange={(v) => update({ defaultStyle: v })}
                options={[
                  { value: 'BAR', label: 'Bar (vertical)' },
                  { value: 'BAR_HORIZONTAL', label: 'Bar (horizontal)' },
                  { value: 'BAR_GROUPED', label: 'Bar (grouped)' },
                  { value: 'BAR_STACKED', label: 'Bar (stacked)' },
                  { value: 'LINE', label: 'Line' },
                  { value: 'LINE_GROUPED', label: 'Line (multi-series)' },
                  { value: 'AREA', label: 'Area' },
                  { value: 'PIE', label: 'Pie' },
                  { value: 'DONUT', label: 'Donut' },
                  { value: 'SCATTER', label: 'Scatter' },
                ]}
              />
            </Field>
            <Field label="X axis">
              <Select
                value={cfg.xAxis}
                placeholder="(first column)"
                allowClear
                style={{ width: '100%' }}
                onChange={(v) => update({ xAxis: v })}
                options={colOptions}
              />
            </Field>
            <Field label="Y axis">
              <Select
                value={cfg.yAxis}
                placeholder="(next column)"
                allowClear
                style={{ width: '100%' }}
                onChange={(v) => update({ yAxis: v })}
                options={colOptions}
              />
            </Field>
            <Field label="Aggregation">
              <Select
                value={cfg.aggregation || 'sum'}
                style={{ width: '100%' }}
                onChange={(v) => update({ aggregation: v })}
                options={[
                  { value: 'sum', label: 'Sum' },
                  { value: 'avg', label: 'Average' },
                  { value: 'min', label: 'Min' },
                  { value: 'max', label: 'Max' },
                  { value: 'count', label: 'Count' },
                  { value: 'countDistinct', label: 'Count (distinct)' },
                ]}
              />
            </Field>
            {seriesStyles.has(cfg.defaultStyle) && (
              <Field label="Series field">
                <Select
                  value={cfg.seriesField}
                  placeholder="Pick a categorical field"
                  allowClear
                  style={{ width: '100%' }}
                  onChange={(v) => update({ seriesField: v })}
                  options={colOptions.filter(
                    (o) => o.value !== cfg.xAxis && o.value !== cfg.yAxis,
                  )}
                />
              </Field>
            )}
          </>
        );
      }

      case 'SQL_BLOCK':
        return (
          <>
            <Field label="Format SQL">
              <Switch
                checked={!!cfg.formatted}
                onChange={(v) => update({ formatted: v })}
              />
            </Field>
            <Field label="Max lines">
              <InputNumber
                value={cfg.maxLines}
                min={5}
                max={200}
                onChange={(v) => update({ maxLines: v })}
              />
            </Field>
          </>
        );

      case 'METRIC_CARD':
        return (
          <>
            <Field label="Label">
              <Input
                value={cfg.label || ''}
                onChange={(e) => update({ label: e.target.value })}
              />
            </Field>
            <Field label="Value column">
              <Input
                value={cfg.valueColumn || ''}
                placeholder="auto-detect if blank"
                onChange={(e) => update({ valueColumn: e.target.value })}
              />
            </Field>
            <Field label="Format">
              <Select
                value={cfg.format}
                allowClear
                style={{ width: '100%' }}
                onChange={(v) => update({ format: v })}
                options={[
                  { value: 'number', label: 'Number' },
                  { value: 'currency', label: 'Currency (USD)' },
                  { value: 'percent', label: 'Percent' },
                ]}
              />
            </Field>
            <Field label="Prefix">
              <Input
                value={cfg.prefix || ''}
                style={{ width: 120 }}
                onChange={(e) => update({ prefix: e.target.value })}
              />
            </Field>
            <Field label="Suffix">
              <Input
                value={cfg.suffix || ''}
                style={{ width: 120 }}
                onChange={(e) => update({ suffix: e.target.value })}
              />
            </Field>
          </>
        );

      case 'DIVIDER':
        return (
          <>
            <Field label="Style">
              <Select
                value={cfg.style || 'solid'}
                style={{ width: '100%' }}
                onChange={(v) => update({ style: v })}
                options={[
                  { value: 'solid', label: 'Solid' },
                  { value: 'dashed', label: 'Dashed' },
                  { value: 'dotted', label: 'Dotted' },
                  { value: 'double', label: 'Double' },
                ]}
              />
            </Field>
            <Field label="Thickness (px)">
              <InputNumber
                value={cfg.thickness ?? 1}
                min={1}
                max={12}
                step={1}
                onChange={(v) => update({ thickness: v })}
              />
            </Field>
            <Field label="Color">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input
                  type="color"
                  value={cfg.color || '#d9d9d9'}
                  onChange={(e) => update({ color: e.target.value })}
                  style={{
                    width: 36,
                    height: 24,
                    border: '1px solid var(--gray-4)',
                    background: 'none',
                    cursor: 'pointer',
                  }}
                />
                <Input
                  value={cfg.color || ''}
                  placeholder="#d9d9d9"
                  onChange={(e) => update({ color: e.target.value })}
                  style={{ flex: 1 }}
                />
              </div>
            </Field>
          </>
        );

      case 'SPACER':
        return (
          <Field label="Height (px)">
            <InputNumber
              value={cfg.height}
              min={4}
              max={200}
              onChange={(v) => update({ height: v })}
            />
          </Field>
        );

      case 'CUSTOM_TEXT':
        return (
          <Field label="Markdown content">
            <Input.TextArea
              value={cfg.markdown || ''}
              rows={6}
              onChange={(e) => update({ markdown: e.target.value })}
            />
          </Field>
        );

      default:
        return (
          <Typography.Text type="secondary">
            No config for this section type.
          </Typography.Text>
        );
    }
  };

  return (
    <div style={{ padding: '0 4px' }}>
      <Typography.Text strong style={{ display: 'block', marginBottom: 12 }}>
        Configure: {section.type}
      </Typography.Text>
      {renderFields()}
    </div>
  );
}

const FORMAT_OPTIONS: Array<{ value: DataTableColumnFormat; label: string }> = [
  { value: 'auto', label: 'Auto' },
  { value: 'number', label: 'Number' },
  { value: 'decimal', label: 'Decimal' },
  { value: 'percent', label: 'Percent' },
  { value: 'currency', label: 'Currency' },
  { value: 'date', label: 'Date' },
  { value: 'datetime', label: 'Datetime' },
  { value: 'text', label: 'Text' },
];

const AGG_OPTIONS: Array<{ value: DataTableAggregationFn; label: string }> = [
  { value: 'sum', label: 'Sum' },
  { value: 'avg', label: 'Average' },
  { value: 'min', label: 'Min' },
  { value: 'max', label: 'Max' },
  { value: 'count', label: 'Count' },
  { value: 'countDistinct', label: 'Count (distinct)' },
];

function renderDataTableConfig(
  cfg: DataTableSectionConfig,
  update: (patch: Partial<DataTableSectionConfig>) => void,
  columns: Array<{ name: string; type?: string }>,
) {
  const mode = cfg.mode ?? 'flat';
  const columnOptions = columns.map((c) => ({ value: c.name, label: c.name }));
  const pivot: DataTablePivotConfig = cfg.pivot ?? {
    rows: [],
    cols: [],
    values: [],
    totals: {},
  };

  const updatePivot = (patch: Partial<DataTablePivotConfig>) =>
    update({ pivot: { ...pivot, ...patch } });

  const updateTotals = (
    patch: Partial<NonNullable<DataTablePivotConfig['totals']>>,
  ) =>
    updatePivot({
      totals: { ...(pivot.totals ?? {}), ...patch },
    });

  const addValue = () => {
    const firstUnused = columns.find(
      (c) => !pivot.values.some((v) => v.field === c.name),
    );
    if (!firstUnused) return;
    updatePivot({
      values: [
        ...pivot.values,
        { field: firstUnused.name, aggregation: 'sum' },
      ],
    });
  };

  const removeValue = (idx: number) =>
    updatePivot({
      values: pivot.values.filter((_, i) => i !== idx),
    });

  const updateValue = (idx: number, patch: Partial<DataTablePivotValue>) =>
    updatePivot({
      values: pivot.values.map((v, i) => (i === idx ? { ...v, ...patch } : v)),
    });

  const columnOverrides = cfg.columnOverrides ?? {};
  const patchOverride = (
    name: string,
    patch: Partial<DataTableColumnOverride>,
  ) =>
    update({
      columnOverrides: {
        ...columnOverrides,
        [name]: { ...(columnOverrides[name] ?? {}), ...patch },
      },
    });

  return (
    <>
      <Field label="Display mode">
        <Radio.Group
          value={mode}
          onChange={(e) => update({ mode: e.target.value })}
        >
          <Radio.Button value="flat">Flat table</Radio.Button>
          <Radio.Button value="pivot">Pivot</Radio.Button>
        </Radio.Group>
      </Field>

      {mode === 'flat' && (
        <>
          <Field label="Max rows">
            <InputNumber
              value={cfg.maxRows}
              min={1}
              max={5000}
              onChange={(v) => update({ maxRows: v as number })}
            />
          </Field>
          <Field label="Show column types">
            <Switch
              checked={!!cfg.showColumnTypes}
              onChange={(v) => update({ showColumnTypes: v })}
            />
          </Field>
          <Field label="Striped rows">
            <Switch
              checked={!!cfg.striped}
              onChange={(v) => update({ striped: v })}
            />
          </Field>
        </>
      )}

      {mode === 'pivot' && (
        <>
          <Field label="Row dimensions (outer → inner)">
            <Select
              mode="multiple"
              value={pivot.rows}
              options={columnOptions}
              style={{ width: '100%' }}
              placeholder="Pick columns to group rows by"
              onChange={(v) => updatePivot({ rows: v as string[] })}
            />
          </Field>
          <Field label="Column dimensions">
            <Select
              mode="multiple"
              value={pivot.cols}
              options={columnOptions}
              style={{ width: '100%' }}
              placeholder="Pick columns to pivot across"
              onChange={(v) => updatePivot({ cols: v as string[] })}
            />
          </Field>
          <Field label="Values (measures)">
            <Space direction="vertical" size={6} style={{ width: '100%' }}>
              {pivot.values.map((v, idx) => (
                <Space key={idx} style={{ width: '100%' }}>
                  <Select
                    value={v.field}
                    options={columnOptions}
                    style={{ width: 160 }}
                    onChange={(val) => updateValue(idx, { field: val })}
                  />
                  <Select
                    value={v.aggregation}
                    options={AGG_OPTIONS}
                    style={{ width: 140 }}
                    onChange={(val) => updateValue(idx, { aggregation: val })}
                  />
                  <Button
                    size="small"
                    type="text"
                    icon={<DeleteOutlined />}
                    onClick={() => removeValue(idx)}
                    aria-label="Remove value"
                  />
                </Space>
              ))}
              <Button
                size="small"
                icon={<PlusOutlined />}
                onClick={addValue}
                disabled={columns.length === 0}
              >
                Add value
              </Button>
            </Space>
          </Field>
          <Field label="Row totals">
            <Space direction="vertical" size={4}>
              <Space>
                <Switch
                  checked={!!pivot.totals?.rowGrandTotals}
                  onChange={(v) => updateTotals({ rowGrandTotals: v })}
                />
                <span style={{ fontSize: 12 }}>Grand total</span>
              </Space>
              <Space>
                <Switch
                  checked={!!pivot.totals?.rowSubTotals}
                  onChange={(v) => updateTotals({ rowSubTotals: v })}
                />
                <span style={{ fontSize: 12 }}>Subtotals</span>
              </Space>
            </Space>
          </Field>
          <Field label="Column totals">
            <Space direction="vertical" size={4}>
              <Space>
                <Switch
                  checked={!!pivot.totals?.colGrandTotals}
                  onChange={(v) => updateTotals({ colGrandTotals: v })}
                />
                <span style={{ fontSize: 12 }}>Grand total</span>
              </Space>
              <Space>
                <Switch
                  checked={!!pivot.totals?.colSubTotals}
                  onChange={(v) => updateTotals({ colSubTotals: v })}
                />
                <span style={{ fontSize: 12 }}>Subtotals</span>
              </Space>
            </Space>
          </Field>
        </>
      )}

      <Field label="Interaction">
        <Space direction="vertical" size={4}>
          <Space>
            <Switch
              checked={cfg.enableSort !== false}
              onChange={(v) => update({ enableSort: v })}
            />
            <span style={{ fontSize: 12 }}>Sort columns</span>
          </Space>
          <Space>
            <Switch
              checked={cfg.enableFilter !== false}
              onChange={(v) => update({ enableFilter: v })}
            />
            <span style={{ fontSize: 12 }}>Filter rows</span>
          </Space>
          <Space>
            <Switch
              checked={cfg.enableResize !== false}
              onChange={(v) => update({ enableResize: v })}
            />
            <span style={{ fontSize: 12 }}>Resize columns</span>
          </Space>
        </Space>
      </Field>

      <Field label="Height (px)">
        <InputNumber
          value={cfg.height ?? 400}
          min={180}
          max={1200}
          step={20}
          onChange={(v) => update({ height: v as number })}
        />
      </Field>

      {columns.length > 0 && (
        <Field label="Column overrides">
          <Collapse
            size="small"
            items={columns.map((col) => {
              const ov = columnOverrides[col.name] ?? {};
              return {
                key: col.name,
                label: `${col.name}${col.type ? ` · ${col.type}` : ''}`,
                children: (
                  <Space
                    direction="vertical"
                    size={6}
                    style={{ width: '100%' }}
                  >
                    <Space>
                      <Switch
                        checked={!ov.hidden}
                        onChange={(v) =>
                          patchOverride(col.name, { hidden: !v })
                        }
                      />
                      <span style={{ fontSize: 12 }}>Visible</span>
                    </Space>
                    <Input
                      placeholder="Label"
                      value={ov.label ?? ''}
                      onChange={(e) =>
                        patchOverride(col.name, { label: e.target.value })
                      }
                    />
                    <Select
                      style={{ width: '100%' }}
                      value={ov.format ?? 'auto'}
                      options={FORMAT_OPTIONS}
                      onChange={(v) => patchOverride(col.name, { format: v })}
                    />
                    <Space>
                      <InputNumber
                        placeholder="Decimals"
                        value={ov.decimalPlaces}
                        min={0}
                        max={10}
                        onChange={(v) =>
                          patchOverride(col.name, {
                            decimalPlaces: (v ?? undefined) as
                              | number
                              | undefined,
                          })
                        }
                      />
                      <Select
                        value={ov.align ?? 'auto'}
                        style={{ width: 110 }}
                        options={[
                          { value: 'auto', label: 'Auto align' },
                          { value: 'left', label: 'Left' },
                          { value: 'center', label: 'Center' },
                          { value: 'right', label: 'Right' },
                        ]}
                        onChange={(v) =>
                          patchOverride(col.name, {
                            align:
                              v === 'auto'
                                ? undefined
                                : (v as 'left' | 'center' | 'right'),
                          })
                        }
                      />
                    </Space>
                    <Space>
                      <Input
                        placeholder="Prefix"
                        value={ov.prefix ?? ''}
                        style={{ width: 110 }}
                        onChange={(e) =>
                          patchOverride(col.name, { prefix: e.target.value })
                        }
                      />
                      <Input
                        placeholder="Suffix"
                        value={ov.suffix ?? ''}
                        style={{ width: 110 }}
                        onChange={(e) =>
                          patchOverride(col.name, { suffix: e.target.value })
                        }
                      />
                    </Space>
                  </Space>
                ),
              };
            })}
          />
        </Field>
      )}
    </>
  );
}
