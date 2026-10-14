// Free-form natural-language refinement for the current pivot. Submits
// the hint to adjustThreadResponseDrillDown — the AI returns a new
// pivot config which the parent swaps in.
//
// Visual pattern borrowed from NewChartAnswer.tsx's "Refine" input row
// (Space.Compact with an Input + primary Button) so both AI-iteration
// affordances feel like the same control.

import { useState } from 'react';
import { Button, Input, Space } from 'antd';
import SendOutlined from '@ant-design/icons/SendOutlined';

export interface DrillDownRefineInputProps {
  loading?: boolean;
  disabled?: boolean;
  // Fired when the user submits a non-empty hint. The parent calls the
  // adjustThreadResponseDrillDown mutation and clears the input.
  onSubmit: (hint: string) => void;
  placeholder?: string;
}

const DEFAULT_PLACEHOLDER =
  "Refine with AI: 'summarize by Region and Quarter', 'average instead of sum', 'drop the Region row'…";

export function DrillDownRefineInput({
  loading = false,
  disabled = false,
  onSubmit,
  placeholder = DEFAULT_PLACEHOLDER,
}: DrillDownRefineInputProps) {
  const [hint, setHint] = useState('');

  const submit = () => {
    const trimmed = hint.trim();
    if (!trimmed) return;
    onSubmit(trimmed);
    setHint('');
  };

  return (
    <Space.Compact style={{ width: '100%', maxWidth: 720 }}>
      <Input
        placeholder={placeholder}
        value={hint}
        onChange={(e) => setHint(e.target.value)}
        onPressEnter={submit}
        disabled={disabled || loading}
        allowClear
      />
      <Button
        type="primary"
        onClick={submit}
        loading={loading}
        disabled={disabled || !hint.trim()}
        icon={<SendOutlined />}
      >
        Refine
      </Button>
    </Space.Compact>
  );
}

export default DrillDownRefineInput;
