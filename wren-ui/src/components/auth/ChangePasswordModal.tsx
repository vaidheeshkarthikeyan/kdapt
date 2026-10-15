import { useState } from 'react';
import { Alert, Form, Input, Modal, message } from 'antd';
import { useAuth } from '@/contexts/AuthContext';

interface Props {
  visible: boolean;
  onClose: () => void;
}

export default function ChangePasswordModal({ visible, onClose }: Props) {
  const { changePassword } = useAuth();
  const [form] = Form.useForm();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const close = () => {
    form.resetFields();
    setError(null);
    onClose();
  };

  const onOk = async () => {
    const values = await form.validateFields();
    setError(null);
    setSubmitting(true);
    try {
      await changePassword(values.currentPassword, values.newPassword);
      message.success('Password changed');
      close();
    } catch (err: any) {
      setError(err?.message || 'Password change failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      title="Change password"
      open={visible}
      onOk={onOk}
      onCancel={close}
      okText="Change password"
      confirmLoading={submitting}
      destroyOnClose
    >
      {error && (
        <Alert
          type="error"
          message={error}
          showIcon
          style={{ marginBottom: 16 }}
        />
      )}
      <Form form={form} layout="vertical">
        <Form.Item
          label="Current password"
          name="currentPassword"
          rules={[{ required: true }]}
        >
          <Input.Password autoComplete="current-password" autoFocus />
        </Form.Item>
        <Form.Item
          label="New password"
          name="newPassword"
          rules={[{ required: true, min: 8, max: 128 }]}
        >
          <Input.Password autoComplete="new-password" />
        </Form.Item>
        <Form.Item
          label="Confirm new password"
          name="confirmPassword"
          dependencies={['newPassword']}
          rules={[
            { required: true },
            ({ getFieldValue }) => ({
              validator: (_, value) =>
                !value || value === getFieldValue('newPassword')
                  ? Promise.resolve()
                  : Promise.reject(new Error('Passwords do not match')),
            }),
          ]}
        >
          <Input.Password autoComplete="new-password" />
        </Form.Item>
      </Form>
    </Modal>
  );
}
