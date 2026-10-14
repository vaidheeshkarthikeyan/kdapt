// Lets the viewer override the AI's suggested grouping for the multi-page
// records table. Pre-fills from suggested_groupings; "Clear" falls back to
// flat pagination.

import { Button, Select, Space, Typography } from 'antd';
import ClearOutlined from '@ant-design/icons/ClearOutlined';
import type { ColumnMeta, GroupByConfig } from './types';

const { Text } = Typography;

interface Props {
  columns: ColumnMeta[];
  config: GroupByConfig;
  onChange: (next: GroupByConfig) => void;
}

const NUMERIC_TYPE_HINTS = [
  'int',
  'float',
  'double',
  'decimal',
  'numeric',
  'number',
];

function isNumericColumn(col: ColumnMeta): boolean {
  const t = (col.type || '').toLowerCase();
  return NUMERIC_TYPE_HINTS.some((hint) => t.includes(hint));
}

export default function GroupByPicker({ columns, config, onChange }: Props) {
  const allColumnOptions = columns.map((c) => ({
    label: c.name,
    value: c.name,
  }));
  const numericColumnOptions = columns
    .filter(isNumericColumn)
    .map((c) => ({ label: c.name, value: c.name }));

  const onGroupByChange = (next: string[]) => {
    onChange({ ...config, groupBy: next });
  };

  const onSubtotalsChange = (next: string[]) => {
    onChange({ ...config, subtotalColumns: next });
  };

  const onClear = () => {
    onChange({ groupBy: [], subtotalColumns: [] });
  };

  return (
    <Space wrap align="center" size="small" style={{ width: '100%' }}>
      <Text type="secondary" style={{ fontSize: 12 }}>
        Group by
      </Text>
      <Select
        mode="multiple"
        size="small"
        allowClear
        style={{ minWidth: 220 }}
        placeholder="Pick break columns (in order)"
        value={config.groupBy}
        options={allColumnOptions}
        onChange={onGroupByChange}
      />
      <Text type="secondary" style={{ fontSize: 12 }}>
        Subtotals
      </Text>
      <Select
        mode="multiple"
        size="small"
        allowClear
        style={{ minWidth: 200 }}
        placeholder="Numeric columns to sum"
        value={config.subtotalColumns}
        options={numericColumnOptions}
        onChange={onSubtotalsChange}
        disabled={numericColumnOptions.length === 0}
      />
      <Button
        size="small"
        icon={<ClearOutlined />}
        onClick={onClear}
        disabled={
          config.groupBy.length === 0 && config.subtotalColumns.length === 0
        }
      >
        Clear grouping
      </Button>
    </Space>
  );
}
