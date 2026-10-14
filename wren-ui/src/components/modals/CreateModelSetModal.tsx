import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { gql, useMutation, useQuery } from '@apollo/client';
import { Form, Input, Modal, Select, Alert, Typography } from 'antd';
import { useModelSet } from '@/contexts/ModelSetContext';

const LIST_DATA_SOURCES = gql`
  query ListDataSourcesForModelSet {
    listDataSources {
      id
      displayName
      type
    }
  }
`;

const CREATE_MODEL_SET = gql`
  mutation CreateModelSet($data: CreateModelSetInput!) {
    createModelSet(data: $data) {
      id
      displayName
    }
  }
`;

interface Props {
  open: boolean;
  onClose: () => void;
}

export default function CreateModelSetModal({ open, onClose }: Props) {
  const router = useRouter();
  const [form] = Form.useForm();
  const [error, setError] = useState<string | null>(null);
  const { refresh, setActive } = useModelSet();

  const dsQuery = useQuery(LIST_DATA_SOURCES, {
    skip: !open,
    fetchPolicy: 'network-only',
  });

  const [createModelSet, { loading }] = useMutation(CREATE_MODEL_SET);

  useEffect(() => {
    if (!open) {
      form.resetFields();
      setError(null);
    }
  }, [open, form]);

  const onOk = async () => {
    try {
      const values = await form.validateFields();
      const { data } = await createModelSet({ variables: { data: values } });
      const id = data?.createModelSet?.id;
      await refresh();
      if (id) await setActive(id);
      onClose();
      // New ModelSets start with zero Tables. Drop the user into the same
      // table-picker → relationships wizard the first-time onboarding uses,
      // scoped to this new ModelSet via ?modelSetId=N. The setup hooks read
      // that query param to skip the connection step and rewire the back
      // button to exit cleanly.
      if (id) {
        router.push({
          pathname: '/setup/models',
          query: { modelSetId: String(id) },
        });
      }
    } catch (err: any) {
      if (err?.errorFields) return;
      setError(err?.message ?? 'Failed to create Model');
    }
  };

  const dataSources = dsQuery.data?.listDataSources ?? [];
  const noDataSources = !dsQuery.loading && dataSources.length === 0;

  return (
    <Modal
      title="Create New Model"
      open={open}
      onOk={onOk}
      onCancel={onClose}
      confirmLoading={loading}
      okText="Create"
      okButtonProps={{ disabled: noDataSources }}
    >
      {error && (
        <Alert
          type="error"
          message={error}
          showIcon
          style={{ marginBottom: 12 }}
        />
      )}
      {noDataSources && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 12 }}
          message="No Data Source configured yet"
          description="Add a Data Source from Settings before creating a Model."
        />
      )}
      <Form form={form} layout="vertical" disabled={noDataSources}>
        <Form.Item
          name="displayName"
          label="Model Name"
          rules={[{ required: true, message: 'Please name this Model' }]}
        >
          <Input
            placeholder="e.g. Sales, HR, Finance"
            autoFocus
            maxLength={64}
          />
        </Form.Item>
        <Form.Item
          name="dataSourceId"
          label="Data Source"
          rules={[{ required: true, message: 'Pick the shared Data Source' }]}
          extra={
            dataSources.length > 1 ? (
              <Typography.Text type="warning" style={{ fontSize: 12 }}>
                Multiple Data Sources detected. The ID in parentheses helps you
                tell duplicates apart. Use Settings → Models → "Clean up unused
                Data Sources" to remove orphans.
              </Typography.Text>
            ) : null
          }
        >
          <Select
            loading={dsQuery.loading}
            placeholder="Select the data source this Model uses"
            options={dataSources.map((ds: any) => ({
              value: ds.id,
              label: `${ds.displayName} · ${ds.type} (id ${ds.id})`,
            }))}
          />
        </Form.Item>
        <Form.Item
          name="schema"
          label="Schema"
          tooltip="Optional. Different Models on the same Data Source typically point at different schemas."
        >
          <Input placeholder="e.g. SALES, HR" />
        </Form.Item>
        <Form.Item name="catalog" label="Catalog" tooltip="Optional.">
          <Input placeholder="e.g. wrenai" />
        </Form.Item>
      </Form>
    </Modal>
  );
}
