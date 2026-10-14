import { Tag } from 'antd';
import CloseCircleFilled from '@ant-design/icons/CloseCircleFilled';
import WarningFilled from '@ant-design/icons/WarningFilled';
import ClockCircleFilled from '@ant-design/icons/ClockCircleFilled';
import CheckCircleFilled from '@ant-design/icons/CheckCircleFilled';
import InboxOutlined from '@ant-design/icons/InboxOutlined';
import StopOutlined from '@ant-design/icons/StopOutlined';
import type { PlanStatus } from './api';
import { PLAN_STATUS_COLOR, SEVERITY_COLOR, URGENCY_COLOR } from './theme';

// Status always ships as icon + label, never colour alone.
const STATUS_ICON: Record<PlanStatus, React.ReactNode> = {
  Critical: <CloseCircleFilled />,
  'At Risk': <WarningFilled />,
  'Order Now': <ClockCircleFilled />,
  Healthy: <CheckCircleFilled />,
  Excess: <InboxOutlined />,
  Discontinued: <StopOutlined />,
};

const tagStyle = (color: string) => ({
  color,
  borderColor: color,
  background: 'transparent',
  fontWeight: 500,
});

export const PlanStatusTag = ({ status }: { status: PlanStatus }) => (
  <Tag icon={STATUS_ICON[status]} style={tagStyle(PLAN_STATUS_COLOR[status])}>
    {status}
  </Tag>
);

export const SeverityTag = ({ severity }: { severity: string }) => (
  <Tag
    icon={
      severity === 'High' ? (
        <CloseCircleFilled />
      ) : severity === 'Medium' ? (
        <WarningFilled />
      ) : undefined
    }
    style={tagStyle(SEVERITY_COLOR[severity])}
  >
    {severity}
  </Tag>
);

export const UrgencyTag = ({ urgency }: { urgency: string }) => (
  <Tag
    icon={
      urgency === 'Expedite' ? (
        <CloseCircleFilled />
      ) : urgency === 'Planned' ? undefined : (
        <ClockCircleFilled />
      )
    }
    style={tagStyle(URGENCY_COLOR[urgency])}
  >
    {urgency}
  </Tag>
);
