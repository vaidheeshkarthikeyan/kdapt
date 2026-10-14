// Collapsible card displaying the AI's reasoning + description for the
// current pivot layout. Hidden when neither field is set so generated
// drill-downs that omit narration don't show an empty box.

import { useState } from 'react';
import { Card, Typography, Button } from 'antd';
import RobotOutlined from '@ant-design/icons/RobotOutlined';
import DownOutlined from '@ant-design/icons/DownOutlined';
import UpOutlined from '@ant-design/icons/UpOutlined';

const { Text, Paragraph } = Typography;

export interface DrillDownReasoningCardProps {
  reasoning?: string | null;
  description?: string | null;
  defaultOpen?: boolean;
}

export function DrillDownReasoningCard({
  reasoning,
  description,
  defaultOpen = true,
}: DrillDownReasoningCardProps) {
  const [open, setOpen] = useState(defaultOpen);
  const hasContent = !!(reasoning?.trim() || description?.trim());
  if (!hasContent) return null;

  return (
    <Card
      size="small"
      style={{ marginBottom: 12 }}
      bodyStyle={{ padding: '8px 12px' }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <RobotOutlined style={{ color: '#1677ff' }} />
        <Text strong>AI rationale</Text>
        <Button
          type="text"
          size="small"
          style={{ marginLeft: 'auto' }}
          icon={open ? <UpOutlined /> : <DownOutlined />}
          onClick={() => setOpen((o) => !o)}
        />
      </div>
      {open && (
        <div style={{ marginTop: 6 }}>
          {description?.trim() && (
            <Paragraph style={{ marginBottom: reasoning ? 4 : 0 }}>
              {description}
            </Paragraph>
          )}
          {reasoning?.trim() && (
            <Paragraph type="secondary" style={{ marginBottom: 0 }}>
              {reasoning}
            </Paragraph>
          )}
        </div>
      )}
    </Card>
  );
}

export default DrillDownReasoningCard;
