import { useEffect } from 'react';
import { Form, Input, Modal, Select, message } from 'antd';
import { useCreateSavedReportMutation } from '@/apollo/client/graphql/savedReport.generated';
import { useReportTemplatesQuery } from '@/apollo/client/graphql/reportTemplate.generated';
import type { ReportTemplate } from '@/components/report/types';

interface Props {
  open: boolean;
  threadResponseId: number | null;
  initialTemplateId?: number | null;
  onClose: () => void;
  onSaved: (savedReportId: number) => void;
}

export default function SaveReportModal({
  open,
  threadResponseId,
  initialTemplateId,
  onClose,
  onSaved,
}: Props) {
  const [form] = Form.useForm();

  const { data: templatesData } = useReportTemplatesQuery({
    fetchPolicy: 'cache-and-network',
    skip: !open,
  });
  const templates = (templatesData?.reportTemplates || []) as ReportTemplate[];

  const [createSavedReport, { loading }] = useCreateSavedReportMutation({
    refetchQueries: ['SavedReports'],
    onCompleted: (data) => {
      message.success('Report saved successfully.');
      onSaved(data.createSavedReport.id);
      form.resetFields();
    },
    onError: (err) => {
      console.error(err);
      message.error('Failed to save report.');
    },
  });

  useEffect(() => {
    if (open && initialTemplateId) {
      form.setFieldsValue({ templateId: initialTemplateId });
    }
  }, [open, initialTemplateId, form]);

  const handleOk = async () => {
    const values = await form.validateFields();
    if (!threadResponseId) return;
    await createSavedReport({
      variables: {
        data: {
          name: values.name,
          description: values.description || undefined,
          threadResponseId,
          templateId: values.templateId,
        },
      },
    });
  };

  return (
    <Modal
      title="Save to Reports"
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
          <Input placeholder="e.g. Q4 Sales Summary" maxLength={255} />
        </Form.Item>
        <Form.Item name="description" label="Description (optional)">
          <Input.TextArea
            rows={2}
            placeholder="Brief description of this report"
            maxLength={500}
          />
        </Form.Item>
        <Form.Item
          name="templateId"
          label="Template"
          rules={[{ required: true, message: 'Please select a template.' }]}
        >
          <Select
            placeholder="Select a template"
            options={templates.map((t) => ({ label: t.name, value: t.id }))}
          />
        </Form.Item>
      </Form>
    </Modal>
  );
}
