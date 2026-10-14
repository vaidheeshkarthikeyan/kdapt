import { Button, Tooltip } from 'antd';
import { ReportSectionType } from '../types';

const SECTION_TYPES: Array<{
  type: ReportSectionType;
  label: string;
  description: string;
}> = [
  {
    type: 'HEADING',
    label: 'Heading',
    description: 'Section title or subtitle',
  },
  {
    type: 'AI_ANSWER',
    label: 'AI Answer',
    description: 'Narrative text from the AI',
  },
  {
    type: 'DATA_TABLE',
    label: 'Data Table',
    description: 'Query result rows as a table',
  },
  {
    type: 'CHART_ECHARTS',
    label: 'Chart (ECharts)',
    description: 'ECharts visualization',
  },
  {
    type: 'CHART_VISX',
    label: 'Chart (Visx)',
    description: 'Visx smart chart',
  },
  { type: 'SQL_BLOCK', label: 'SQL Block', description: 'Formatted SQL query' },
  {
    type: 'METRIC_CARD',
    label: 'Metric Card',
    description: 'Single KPI number',
  },
  { type: 'DIVIDER', label: 'Divider', description: 'Horizontal rule' },
  { type: 'SPACER', label: 'Spacer', description: 'Blank vertical space' },
  {
    type: 'CUSTOM_TEXT',
    label: 'Custom Text',
    description: 'Static markdown content',
  },
];

interface Props {
  onAdd: (type: ReportSectionType) => void;
}

export default function SectionTypeSelector({ onAdd }: Props) {
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
      {SECTION_TYPES.map(({ type, label, description }) => (
        <Tooltip key={type} title={description}>
          <Button size="small" onClick={() => onAdd(type)}>
            + {label}
          </Button>
        </Tooltip>
      ))}
    </div>
  );
}
