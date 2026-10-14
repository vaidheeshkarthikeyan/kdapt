import { Form, Input, Modal, message } from 'antd';
import { useCreateSavedFullReportMutation } from '@/apollo/client/graphql/savedFullReport.generated';
import type { GroupByConfig } from '@/components/report/full/types';

interface Props {
  open: boolean;
  threadResponseId: number | null;
  /** Snapshot of the user's current GroupByPicker state, persisted with the saved record. */
  groupByConfig?: GroupByConfig | null;
  /** Snapshot of the user's chosen rows-per-page; null = use renderer default. */
  rowsPerPage?: number | null;
  onClose: () => void;
  onSaved: (savedFullReportId: number) => void;
}

export default function SaveFullReportModal({
  open,
  threadResponseId,
  groupByConfig,
  rowsPerPage,
  onClose,
  onSaved,
}: Props) {
  const [form] = Form.useForm();

  const [createSavedFullReport, { loading }] =
    useCreateSavedFullReportMutation({
      refetchQueries: ['SavedFullReports'],
      onCompleted: (data) => {
        message.success('Full Report saved.');
        onSaved(data.createSavedFullReport.id);
        form.resetFields();
      },
      onError: (err) => {
        console.error(err);
        message.error('Failed to save Full Report.');
      },
    });

  const handleOk = async () => {
    const values = await form.validateFields();
    if (!threadResponseId) return;
    await createSavedFullReport({
      variables: {
        data: {
          name: values.name,
          description: values.description || undefined,
          threadResponseId,
          // Snapshot the current view; viewer applies these on recall.
          groupByConfig: groupByConfig ?? null,
          rowsPerPage: rowsPerPage ?? null,
        },
      },
    });
  };

  return (
    <Modal
      title="Save to Full Reports"
      open={open}
      onOk={handleOk}
      onCancel={() => {
        form.resetFields();
        onClose();
      }}
      okText="Save"
      confirmLoading={loading}
      destroyOnClose
    >
      <Form form={form} layout="vertical" preserve={false}>
        <Form.Item
          name="name"
          label="Report name"
          rules={[{ required: true, message: 'Please enter a name.' }]}
        >
          <Input placeholder="e.g. Vendor Spend — Last 90 Days" maxLength={255} />
        </Form.Item>
        <Form.Item name="description" label="Description (optional)">
          <Input.TextArea
            rows={2}
            placeholder="Brief description of this report"
            maxLength={500}
          />
        </Form.Item>
        <p style={{ color: 'var(--gray-7)', fontSize: 12, marginBottom: 0 }}>
          Saving captures the current grouping and rows-per-page. The data and
          AI-generated answer are regenerated against the latest data each
          time the saved report is opened.
        </p>
      </Form>
    </Modal>
  );
}
