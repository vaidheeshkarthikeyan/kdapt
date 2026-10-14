// SaveDrillDownModal — collects name + description for a new SavedDrillDown.
// Triggered from the "Save to Drill Downs" button inside DrillDownView.
// Snapshots the user's current pivotConfig + drillStack so opening the
// saved record restores exactly the same view; the AI pivot suggestion is
// re-run against fresh data on each recall.

import { useMutation } from '@apollo/client';
import { Form, Input, Modal, message } from 'antd';
import { CREATE_SAVED_DRILL_DOWN } from '@/apollo/client/graphql/drillDown';
import type {
  DrillDownPivotConfig,
  DrillStackEntry,
} from '@/components/drillDown/drillDownUtils';

interface Props {
  open: boolean;
  threadResponseId: number | null;
  pivotConfig: DrillDownPivotConfig | null;
  drillStack: DrillStackEntry[] | null;
  rowsPerPage?: number | null;
  onClose: () => void;
  onSaved: (savedDrillDownId: number) => void;
}

export default function SaveDrillDownModal({
  open,
  threadResponseId,
  pivotConfig,
  drillStack,
  rowsPerPage,
  onClose,
  onSaved,
}: Props) {
  const [form] = Form.useForm();

  const [createSavedDrillDown, { loading }] = useMutation(
    CREATE_SAVED_DRILL_DOWN,
    {
      refetchQueries: ['SavedDrillDowns'],
      onCompleted: (data: any) => {
        message.success('Drill Down saved.');
        onSaved(data.createSavedDrillDown.id);
        form.resetFields();
      },
      onError: (err) => {
        console.error(err);
        message.error('Failed to save Drill Down.');
      },
    },
  );

  const handleOk = async () => {
    const values = await form.validateFields();
    if (!threadResponseId || !pivotConfig) return;
    await createSavedDrillDown({
      variables: {
        data: {
          name: values.name,
          description: values.description || undefined,
          threadResponseId,
          pivotConfig,
          drillStack: drillStack ?? null,
          rowsPerPage: rowsPerPage ?? null,
        },
      },
    });
  };

  return (
    <Modal
      title="Save to Drill Downs"
      open={open}
      onOk={handleOk}
      onCancel={() => {
        form.resetFields();
        onClose();
      }}
      okText="Save"
      confirmLoading={loading}
      destroyOnClose
      okButtonProps={{ disabled: !pivotConfig }}
    >
      <Form form={form} layout="vertical" preserve={false}>
        <Form.Item
          name="name"
          label="Drill Down name"
          rules={[{ required: true, message: 'Please enter a name.' }]}
        >
          <Input
            placeholder="e.g. Vendor Spend by Region"
            maxLength={255}
          />
        </Form.Item>
        <Form.Item name="description" label="Description (optional)">
          <Input.TextArea
            rows={2}
            placeholder="Brief description of this drill-down"
            maxLength={500}
          />
        </Form.Item>
        <p style={{ color: 'var(--gray-7)', fontSize: 12, marginBottom: 0 }}>
          Saving captures the current pivot configuration and drill path.
          The data and AI pivot suggestion are regenerated against the
          latest data each time the saved drill-down is opened.
        </p>
      </Form>
    </Modal>
  );
}
