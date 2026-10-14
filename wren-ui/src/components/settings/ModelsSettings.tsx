import { useState } from 'react';
import {
  Button,
  Modal,
  Popconfirm,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from 'antd';
import {
  EditOutlined,
  DeleteOutlined,
  PlusOutlined,
  ClearOutlined,
} from '@ant-design/icons';
import { gql, useMutation, useQuery } from '@apollo/client';
import { useModelSet } from '@/contexts/ModelSetContext';
import CreateModelSetModal from '@/components/modals/CreateModelSetModal';

const LIST = gql`
  query SettingsListModelSets {
    listModelSets {
      id
      displayName
      catalog
      schema
      dataSource {
        id
        displayName
        type
      }
    }
  }
`;

const RENAME = gql`
  mutation SettingsRenameModelSet(
    $where: ModelSetWhereInput!
    $data: RenameModelSetInput!
  ) {
    renameModelSet(where: $where, data: $data) {
      id
      displayName
    }
  }
`;

const DELETE = gql`
  mutation SettingsDeleteModelSet($where: ModelSetWhereInput!) {
    deleteModelSet(where: $where)
  }
`;

const CLEANUP_ORPHANS = gql`
  mutation CleanupOrphanedDataSources {
    cleanupOrphanedDataSources
  }
`;

interface RowType {
  id: number;
  displayName: string;
  catalog?: string | null;
  schema?: string | null;
  dataSource?: { id: number; displayName: string; type: string } | null;
}

export default function ModelsSettings() {
  const { active, refresh: refreshContext } = useModelSet();
  const { data, loading, refetch } = useQuery(LIST, {
    fetchPolicy: 'cache-and-network',
  });
  const [createOpen, setCreateOpen] = useState(false);
  const [renameModel, setRenameModel] = useState<RowType | null>(null);
  const [renameValue, setRenameValue] = useState('');

  const [renameMutation, renameState] = useMutation(RENAME);
  const [deleteMutation] = useMutation(DELETE);
  const [cleanupMutation, cleanupState] = useMutation(CLEANUP_ORPHANS);

  const onRename = async () => {
    if (!renameModel || !renameValue.trim()) return;
    try {
      await renameMutation({
        variables: {
          where: { id: renameModel.id },
          data: { displayName: renameValue.trim() },
        },
      });
      message.success('Model renamed');
      setRenameModel(null);
      await Promise.all([refetch(), refreshContext()]);
    } catch (err: any) {
      message.error(err?.message ?? 'Rename failed');
    }
  };

  const onDelete = async (row: RowType) => {
    try {
      await deleteMutation({ variables: { where: { id: row.id } } });
      message.success(`Deleted "${row.displayName}"`);
      await Promise.all([refetch(), refreshContext()]);
    } catch (err: any) {
      message.error(err?.message ?? 'Delete failed');
    }
  };

  const onCleanupOrphans = async () => {
    try {
      const { data } = await cleanupMutation();
      const removed = data?.cleanupOrphanedDataSources ?? 0;
      if (removed === 0) {
        message.info('No orphaned Data Sources to clean up');
      } else {
        message.success(`Removed ${removed} orphaned Data Source(s)`);
      }
      await refetch();
    } catch (err: any) {
      message.error(err?.message ?? 'Cleanup failed');
    }
  };

  const columns = [
    {
      title: 'Model',
      dataIndex: 'displayName',
      render: (name: string, row: RowType) => (
        <Space>
          <Typography.Text strong>{name}</Typography.Text>
          {active?.id === row.id && <Tag color="geekblue">Active</Tag>}
        </Space>
      ),
    },
    {
      title: 'Data Source',
      key: 'dataSource',
      render: (_: any, row: RowType) =>
        row.dataSource ? (
          <Space size={4}>
            <span>{row.dataSource.displayName}</span>
            <Tag>{row.dataSource.type}</Tag>
            <Typography.Text type="secondary" style={{ fontSize: 11 }}>
              id {row.dataSource.id}
            </Typography.Text>
          </Space>
        ) : (
          <Typography.Text type="secondary">—</Typography.Text>
        ),
    },
    {
      title: 'Schema',
      dataIndex: 'schema',
      render: (s?: string) => s || <Typography.Text type="secondary">—</Typography.Text>,
    },
    {
      title: 'Catalog',
      dataIndex: 'catalog',
      render: (s?: string) => s || <Typography.Text type="secondary">—</Typography.Text>,
    },
    {
      title: '',
      key: 'actions',
      width: 120,
      render: (_: any, row: RowType) => (
        <Space>
          <Tooltip title="Rename">
            <Button
              type="text"
              icon={<EditOutlined />}
              onClick={() => {
                setRenameModel(row);
                setRenameValue(row.displayName);
              }}
            />
          </Tooltip>
          <Popconfirm
            title="Delete this Model?"
            description="Threads, dashboards, and reports inside this Model will be removed."
            okText="Delete"
            okButtonProps={{ danger: true }}
            onConfirm={() => onDelete(row)}
          >
            <Tooltip title="Delete">
              <Button type="text" danger icon={<DeleteOutlined />} />
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const rows: RowType[] = data?.listModelSets ?? [];

  return (
    <div style={{ padding: 24 }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 16,
        }}
      >
        <div>
          <Typography.Title level={5} style={{ margin: 0 }}>
            Models
          </Typography.Title>
          <Typography.Text type="secondary">
            Multiple Models can share one Data Source. Each Model has its own
            tables, threads, dashboards, and reports.
          </Typography.Text>
        </div>
        <Space>
          <Button
            icon={<ClearOutlined />}
            onClick={onCleanupOrphans}
            loading={cleanupState.loading}
          >
            Clean up unused Data Sources
          </Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setCreateOpen(true)}
          >
            New Model
          </Button>
        </Space>
      </div>

      <Table
        rowKey="id"
        loading={loading}
        columns={columns as any}
        dataSource={rows}
        pagination={false}
        size="middle"
      />

      <CreateModelSetModal
        open={createOpen}
        onClose={() => {
          setCreateOpen(false);
          refetch();
        }}
      />

      <Modal
        title="Rename Model"
        open={renameModel !== null}
        onCancel={() => setRenameModel(null)}
        onOk={onRename}
        okText="Save"
        confirmLoading={renameState.loading}
      >
        <input
          autoFocus
          value={renameValue}
          onChange={(e) => setRenameValue(e.target.value)}
          style={{
            width: '100%',
            padding: '8px 12px',
            fontSize: 14,
            border: '1px solid var(--gray-4)',
            borderRadius: 6,
          }}
        />
      </Modal>
    </div>
  );
}
