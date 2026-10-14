import { Button, Space, Tag, Typography } from 'antd';
import ArrowUpOutlined from '@ant-design/icons/ArrowUpOutlined';
import ArrowDownOutlined from '@ant-design/icons/ArrowDownOutlined';
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import EyeOutlined from '@ant-design/icons/EyeOutlined';
import EyeInvisibleOutlined from '@ant-design/icons/EyeInvisibleOutlined';
import styled from 'styled-components';
import { ReportSection, ReportSectionType } from '../types';

const SECTION_LABELS: Record<ReportSectionType, string> = {
  HEADING: 'Heading',
  AI_ANSWER: 'AI Answer',
  DATA_TABLE: 'Data Table',
  CHART_ECHARTS: 'Chart (ECharts)',
  CHART_VISX: 'Chart (Visx)',
  SQL_BLOCK: 'SQL Block',
  METRIC_CARD: 'Metric Card',
  DIVIDER: 'Divider',
  SPACER: 'Spacer',
  CUSTOM_TEXT: 'Custom Text',
};

const SectionRow = styled.div<{ $selected: boolean }>`
  display: flex;
  align-items: center;
  padding: 8px 10px;
  border: 1px solid
    ${(p) => (p.$selected ? 'var(--geekblue-4)' : 'var(--gray-4)')};
  border-radius: 4px;
  background: ${(p) => (p.$selected ? 'var(--geekblue-1)' : '#fff')};
  cursor: pointer;
  user-select: none;
  &:hover {
    border-color: var(--geekblue-4);
  }
`;

interface Props {
  sections: ReportSection[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onMove: (id: string, direction: 'up' | 'down') => void;
  onToggleVisible: (id: string) => void;
  onDelete: (id: string) => void;
}

export default function TemplateSectionList({
  sections,
  selectedId,
  onSelect,
  onMove,
  onToggleVisible,
  onDelete,
}: Props) {
  const sorted = [...sections].sort((a, b) => a.order - b.order);

  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      {sorted.map((section, idx) => (
        <SectionRow
          key={section.id}
          $selected={section.id === selectedId}
          onClick={() => onSelect(section.id)}
        >
          <div style={{ flex: 1, minWidth: 0 }}>
            <Tag color="blue" style={{ marginRight: 6 }}>
              {SECTION_LABELS[section.type] || section.type}
            </Tag>
            {section.label && (
              <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                {section.label}
              </Typography.Text>
            )}
          </div>
          <Space size={2} onClick={(e) => e.stopPropagation()}>
            <Button
              size="small"
              type="text"
              icon={<ArrowUpOutlined />}
              disabled={idx === 0}
              onClick={() => onMove(section.id, 'up')}
            />
            <Button
              size="small"
              type="text"
              icon={<ArrowDownOutlined />}
              disabled={idx === sorted.length - 1}
              onClick={() => onMove(section.id, 'down')}
            />
            <Button
              size="small"
              type="text"
              icon={
                section.visible ? <EyeOutlined /> : <EyeInvisibleOutlined />
              }
              onClick={() => onToggleVisible(section.id)}
            />
            <Button
              size="small"
              type="text"
              danger
              icon={<DeleteOutlined />}
              onClick={() => onDelete(section.id)}
            />
          </Space>
        </SectionRow>
      ))}
    </Space>
  );
}
