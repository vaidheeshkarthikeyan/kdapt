import { Select, Tag } from 'antd';
import { ReportTemplate } from './types';

interface Props {
  templates: ReportTemplate[];
  value: number | null;
  onChange: (id: number) => void;
  loading?: boolean;
}

export default function TemplateSelectDropdown({
  templates,
  value,
  onChange,
  loading,
}: Props) {
  const options = templates.map((t) => ({
    value: t.id,
    label: (
      <span>
        {t.name}
        {t.isBuiltIn && (
          <Tag style={{ marginLeft: 6, fontSize: 10 }} color="blue">
            Built-in
          </Tag>
        )}
      </span>
    ),
  }));

  return (
    <Select
      style={{ minWidth: 200 }}
      placeholder="Select a template"
      value={value ?? undefined}
      onChange={onChange}
      options={options}
      loading={loading}
      size="small"
    />
  );
}
