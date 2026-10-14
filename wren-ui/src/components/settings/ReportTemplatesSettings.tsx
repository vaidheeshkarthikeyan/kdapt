import { useState } from 'react';
import dynamic from 'next/dynamic';
import {
  Alert,
  Button,
  List,
  Popconfirm,
  Space,
  Tag,
  Typography,
  message,
} from 'antd';
import EditOutlined from '@ant-design/icons/EditOutlined';
import CopyOutlined from '@ant-design/icons/CopyOutlined';
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import {
  useReportTemplatesQuery,
  useDuplicateReportTemplateMutation,
  useDeleteReportTemplateMutation,
  useCreateReportTemplateMutation,
} from '@/apollo/client/graphql/reportTemplate.generated';
import type { ReportTemplate } from '@/components/report/types';

const TemplateBuilderModal = dynamic(
  () => import('@/components/report/builder/TemplateBuilderModal'),
  { ssr: false },
);

/** Build a blank template config on demand so nanoid isn't called at module scope. */
function makeBlankConfig() {
  // Dynamic require so the nanoid ESM module is only loaded inside a browser context.
  // We use `require` lazily to avoid issues during Next.js SSR/module eval.
  let id = 'init-heading';
  try {
    // eslint-disable-next-line @typescript-eslint/no-var-requires
    const { nanoid } = require('nanoid');
    id = nanoid(8);
  } catch {
    id = Math.random().toString(36).slice(2, 10);
  }
  return {
    version: 1 as const,
    theme: {
      primaryColor: '#1890ff',
      fontFamily: 'sans-serif' as const,
      fontSize: 'md' as const,
      pageSize: 'A4' as const,
      orientation: 'portrait' as const,
      headerBgColor: '#003a8c',
      showPageNumbers: true,
      showGeneratedAt: true,
    },
    sections: [
      {
        id,
        type: 'HEADING' as const,
        order: 0,
        visible: true,
        config: { text: '{{question}}', level: 1 as const },
      },
    ],
    metadata: { description: 'Custom template' },
  };
}

export default function ReportTemplatesSettings() {
  const { data, loading, refetch } = useReportTemplatesQuery({
    fetchPolicy: 'cache-and-network',
  });

  const [editing, setEditing] = useState<ReportTemplate | null>(null);

  const [duplicateTemplate] = useDuplicateReportTemplateMutation({
    onCompleted: async (res) => {
      await refetch();
      const copy = res.duplicateReportTemplate as unknown as ReportTemplate;
      message.success(`Duplicated as "${copy.name}"`);
    },
    onError: (err) => message.error(`Duplicate failed: ${err.message}`),
  });

  const [deleteTemplate] = useDeleteReportTemplateMutation({
    onCompleted: async () => {
      await refetch();
      message.success('Template deleted');
    },
    onError: (err) => message.error(`Delete failed: ${err.message}`),
  });

  const [createTemplate] = useCreateReportTemplateMutation({
    onCompleted: async (res) => {
      await refetch();
      const created = res.createReportTemplate as unknown as ReportTemplate;
      setEditing(created);
    },
    onError: (err) => message.error(`Create failed: ${err.message}`),
  });

  const templates = (data?.reportTemplates || []) as ReportTemplate[];

  const onEdit = async (t: ReportTemplate) => {
    if (t.isBuiltIn) {
      const res = await duplicateTemplate({
        variables: { where: { id: t.id } },
      });
      const copy = res.data
        ?.duplicateReportTemplate as unknown as ReportTemplate;
      if (copy) setEditing(copy);
    } else {
      setEditing(t);
    }
  };

  const onCreate = async () => {
    await createTemplate({
      variables: {
        data: { name: 'New Template', config: makeBlankConfig() as any },
      },
    });
  };

  const onBuilderClose = async (saved: boolean) => {
    setEditing(null);
    if (saved) await refetch();
  };

  return (
    <div style={{ padding: 16 }}>
      <Space
        style={{
          width: '100%',
          justifyContent: 'space-between',
          marginBottom: 16,
        }}
      >
        <Typography.Text type="secondary">
          Built-in templates are read-only. Click Edit to create a customizable
          copy, or Create new to start from scratch.
        </Typography.Text>
        <Button type="primary" icon={<PlusOutlined />} onClick={onCreate}>
          Create new
        </Button>
      </Space>

      {templates.length === 0 && !loading && (
        <Alert
          type="info"
          message="No report templates found."
          style={{ marginBottom: 12 }}
        />
      )}

      <List
        loading={loading}
        bordered
        dataSource={templates}
        renderItem={(t) => (
          <List.Item
            actions={[
              <Button
                key="edit"
                type="link"
                size="small"
                icon={<EditOutlined />}
                onClick={() => onEdit(t)}
              >
                Edit
              </Button>,
              <Button
                key="dup"
                type="link"
                size="small"
                icon={<CopyOutlined />}
                onClick={() =>
                  duplicateTemplate({ variables: { where: { id: t.id } } })
                }
              >
                Duplicate
              </Button>,
              t.isBuiltIn ? (
                <span
                  key="del"
                  style={{
                    color: 'var(--gray-6)',
                    fontSize: 12,
                    paddingRight: 4,
                  }}
                >
                  built-in
                </span>
              ) : (
                <Popconfirm
                  key="del"
                  title={`Delete "${t.name}"?`}
                  okText="Delete"
                  okButtonProps={{ danger: true }}
                  onConfirm={() =>
                    deleteTemplate({ variables: { where: { id: t.id } } })
                  }
                >
                  <Button
                    type="link"
                    size="small"
                    danger
                    icon={<DeleteOutlined />}
                  >
                    Delete
                  </Button>
                </Popconfirm>
              ),
            ]}
          >
            <List.Item.Meta
              title={
                <span>
                  {t.name}
                  {t.isBuiltIn && (
                    <Tag color="blue" style={{ marginLeft: 8 }}>
                      Built-in
                    </Tag>
                  )}
                </span>
              }
              description={
                (t.config as any)?.metadata?.description ||
                `${(t.config as any)?.sections?.length || 0} sections`
              }
            />
          </List.Item>
        )}
      />

      {editing && (
        <TemplateBuilderModal
          open
          template={editing}
          reportData={null}
          onClose={onBuilderClose}
        />
      )}
    </div>
  );
}
