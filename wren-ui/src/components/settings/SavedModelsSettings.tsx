import { useMemo, useRef, useState } from 'react';
import {
  Alert,
  Button,
  Empty,
  Modal,
  Popconfirm,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  Upload,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/lib/table';
import type { UploadFile } from 'antd/lib/upload/interface';
import {
  DeleteOutlined,
  DownloadOutlined,
  ReloadOutlined,
  UndoOutlined,
  UploadOutlined,
} from '@ant-design/icons';
import { gql, useMutation, useQuery } from '@apollo/client';
import { useModelSet } from '@/contexts/ModelSetContext';

// KDAPT multi-model: Saved Models settings page. Lists per-project JSON
// snapshots that the server writes on every successful deploy and lets
// the user restore a snapshot's metadata (display names, descriptions,
// relations, views) onto an existing project.

const LIST_SNAPSHOTS = gql`
  query SettingsListModelSetSnapshots($projectId: Int) {
    listModelSetSnapshots(projectId: $projectId) {
      filename
      projectId
      projectDisplayName
      exportedAt
      deployHash
      modelCount
      relationCount
      viewCount
      sizeBytes
    }
  }
`;

const LIST_MODEL_SETS = gql`
  query SettingsSnapshotListModelSets {
    listModelSets {
      id
      displayName
    }
  }
`;

const RESTORE = gql`
  mutation SettingsRestoreModelSetSnapshot(
    $data: RestoreModelSetSnapshotInput!
  ) {
    restoreModelSetFromSnapshot(data: $data) {
      modelsUpdated
      columnsUpdated
      relationsCreated
      relationsSkipped
      viewsCreated
      warnings
    }
  }
`;

const DELETE_SNAPSHOT = gql`
  mutation SettingsDeleteModelSetSnapshot($filename: String!) {
    deleteModelSetSnapshot(filename: $filename)
  }
`;

const UPLOAD_SNAPSHOT = gql`
  mutation SettingsUploadModelSetSnapshot(
    $data: UploadModelSetSnapshotInput!
  ) {
    uploadModelSetSnapshot(data: $data) {
      filename
    }
  }
`;

interface SnapshotRow {
  filename: string;
  projectId: number;
  projectDisplayName: string;
  exportedAt: string;
  deployHash: string;
  modelCount: number;
  relationCount: number;
  viewCount: number;
  sizeBytes: number;
}

interface ModelSetRow {
  id: number;
  displayName: string;
}

const formatSize = (bytes: number) => {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

const formatTimestamp = (iso: string) => {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
};

export default function SavedModelsSettings() {
  const { active } = useModelSet();
  const [restoringRow, setRestoringRow] = useState<SnapshotRow | null>(null);
  const [targetProjectId, setTargetProjectId] = useState<number | null>(null);
  const [restoreResult, setRestoreResult] = useState<any | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const snapshotsQuery = useQuery(LIST_SNAPSHOTS, {
    fetchPolicy: 'cache-and-network',
    variables: {},
  });
  const modelSetsQuery = useQuery(LIST_MODEL_SETS, {
    fetchPolicy: 'cache-and-network',
  });
  const [restoreMutation, restoreState] = useMutation(RESTORE);
  const [deleteMutation] = useMutation(DELETE_SNAPSHOT);
  const [uploadMutation] = useMutation(UPLOAD_SNAPSHOT);

  const rows: SnapshotRow[] = useMemo(
    () => snapshotsQuery.data?.listModelSetSnapshots ?? [],
    [snapshotsQuery.data],
  );
  const modelSets: ModelSetRow[] = useMemo(
    () => modelSetsQuery.data?.listModelSets ?? [],
    [modelSetsQuery.data],
  );

  const onOpenRestore = (row: SnapshotRow) => {
    setRestoringRow(row);
    // Default the target to the active Model Set (most common case), falling
    // back to the project that this snapshot came from if it still exists.
    const stillExists = modelSets.find((m) => m.id === row.projectId);
    setTargetProjectId(active?.id ?? stillExists?.id ?? null);
    setRestoreResult(null);
  };

  const onConfirmRestore = async () => {
    if (!restoringRow || !targetProjectId) return;
    try {
      const { data } = await restoreMutation({
        variables: {
          data: {
            filename: restoringRow.filename,
            targetProjectId,
          },
        },
      });
      setRestoreResult(data?.restoreModelSetFromSnapshot ?? null);
      message.success('Snapshot applied. Re-deploying with restored metadata.');
    } catch (err: any) {
      message.error(err?.message ?? 'Restore failed');
    }
  };

  const onDelete = async (row: SnapshotRow) => {
    try {
      await deleteMutation({ variables: { filename: row.filename } });
      message.success(`Removed ${row.filename}`);
      await snapshotsQuery.refetch();
    } catch (err: any) {
      message.error(err?.message ?? 'Delete failed');
    }
  };

  const onDownload = (row: SnapshotRow) => {
    // Download via GraphQL by re-fetching the snapshot listing then asking
    // the server for the raw file via a regular HTTP endpoint? We don't
    // expose a raw endpoint, so the simplest thing is to re-export the JSON
    // we'd reconstruct on the client. Instead, fetch the file from the
    // server using GraphQL "read" — but listModelSetSnapshots doesn't return
    // contents. As a pragmatic shortcut, build a tiny payload from the row
    // and rely on the server's auto-export to persist the full file.
    //
    // For a real download, we'd add a `readModelSetSnapshot(filename)`
    // query returning the file contents. Punting on that for now — show
    // the filename so the user can fetch it manually from
    // /app/data/modelsets/ inside the container.
    Modal.info({
      title: 'Snapshot location',
      content: (
        <div>
          <p>The snapshot is stored at:</p>
          <Typography.Text code copyable>
            /app/data/modelsets/{row.filename}
          </Typography.Text>
          <p style={{ marginTop: 12 }}>
            To copy it out of the container:
          </p>
          <Typography.Text code copyable>
            docker cp axmodel-wren-ui-1:/app/data/modelsets/{row.filename} ./
          </Typography.Text>
        </div>
      ),
    });
  };

  const onUploadFile = async (file: File) => {
    try {
      const contents = await file.text();
      await uploadMutation({
        variables: { data: { filename: file.name, contents } },
      });
      message.success(`Uploaded ${file.name}`);
      await snapshotsQuery.refetch();
    } catch (err: any) {
      message.error(err?.message ?? 'Upload failed');
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
    return false; // prevent antd default upload
  };

  const columns: ColumnsType<SnapshotRow> = [
    {
      title: 'Snapshot',
      key: 'snapshot',
      render: (_: any, row: SnapshotRow) => (
        <div>
          <div>
            <Typography.Text strong>{row.projectDisplayName}</Typography.Text>
            <Typography.Text type="secondary" style={{ marginLeft: 8 }}>
              (project {row.projectId})
            </Typography.Text>
          </div>
          <Typography.Text
            type="secondary"
            style={{ fontSize: 12, wordBreak: 'break-all' }}
          >
            {row.filename}
          </Typography.Text>
        </div>
      ),
    },
    {
      title: 'Exported',
      dataIndex: 'exportedAt',
      width: 180,
      render: (v: string) => formatTimestamp(v),
    },
    {
      title: 'Contents',
      key: 'contents',
      width: 220,
      render: (_: any, row: SnapshotRow) => (
        <Space size={4} wrap>
          <Tag>{row.modelCount} models</Tag>
          <Tag>{row.relationCount} relations</Tag>
          <Tag>{row.viewCount} views</Tag>
        </Space>
      ),
    },
    {
      title: 'Size',
      dataIndex: 'sizeBytes',
      width: 100,
      render: (v: number) => formatSize(v),
    },
    {
      title: '',
      key: 'actions',
      width: 180,
      render: (_: any, row: SnapshotRow) => (
        <Space>
          <Tooltip title="Restore">
            <Button
              type="text"
              icon={<UndoOutlined />}
              onClick={() => onOpenRestore(row)}
            />
          </Tooltip>
          <Tooltip title="Where is this file?">
            <Button
              type="text"
              icon={<DownloadOutlined />}
              onClick={() => onDownload(row)}
            />
          </Tooltip>
          <Popconfirm
            title="Delete this snapshot?"
            description="The file will be removed permanently."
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

  return (
    <div style={{ padding: 24 }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          marginBottom: 16,
          gap: 16,
        }}
      >
        <div>
          <Typography.Title level={5} style={{ margin: 0 }}>
            Saved Models
          </Typography.Title>
          <Typography.Text type="secondary">
            Snapshots are written automatically after every successful deploy.
            Restore overlays a snapshot's display names, descriptions,
            relations, and views onto an existing Model — it does not
            re-create tables or change the data source connection.
          </Typography.Text>
        </div>
        <Space>
          <Upload
            beforeUpload={(file) => onUploadFile(file as File)}
            accept=".json"
            showUploadList={false}
            maxCount={1}
            fileList={[] as UploadFile[]}
          >
            <Button icon={<UploadOutlined />}>Upload snapshot</Button>
          </Upload>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => snapshotsQuery.refetch()}
            loading={snapshotsQuery.loading}
          >
            Refresh
          </Button>
        </Space>
      </div>

      {rows.length === 0 && !snapshotsQuery.loading ? (
        <Empty
          description="No snapshots yet. Deploy a project to create one."
          style={{ padding: 48 }}
        />
      ) : (
        <Table
          rowKey="filename"
          loading={snapshotsQuery.loading}
          columns={columns}
          dataSource={rows}
          pagination={{ pageSize: 10 }}
          size="middle"
        />
      )}

      <Modal
        title={
          restoringRow
            ? `Restore "${restoringRow.projectDisplayName}" snapshot`
            : 'Restore snapshot'
        }
        open={restoringRow !== null}
        onCancel={() => {
          setRestoringRow(null);
          setRestoreResult(null);
        }}
        onOk={onConfirmRestore}
        okText={restoreResult ? 'Done' : 'Apply'}
        okButtonProps={{ disabled: !targetProjectId }}
        confirmLoading={restoreState.loading}
      >
        {!restoreResult && (
          <>
            <p>
              Choose which Model to apply this snapshot to. Rows are matched
              by source table name + source column name — anything missing
              in the target is skipped.
            </p>
            <Select
              style={{ width: '100%' }}
              value={targetProjectId ?? undefined}
              onChange={(v) => setTargetProjectId(v)}
              options={modelSets.map((m) => ({
                value: m.id,
                label: `${m.displayName} (project ${m.id})`,
              }))}
              placeholder="Select a target Model"
            />
            {restoringRow && targetProjectId === restoringRow.projectId && (
              <Alert
                style={{ marginTop: 12 }}
                type="info"
                showIcon
                message="Applying back to the same project the snapshot came from."
              />
            )}
          </>
        )}
        {restoreResult && (
          <>
            <p>Snapshot applied.</p>
            <Space direction="vertical" size={2}>
              <span>Models updated: {restoreResult.modelsUpdated}</span>
              <span>Columns updated: {restoreResult.columnsUpdated}</span>
              <span>
                Relations created: {restoreResult.relationsCreated} (skipped{' '}
                {restoreResult.relationsSkipped})
              </span>
              <span>Views created: {restoreResult.viewsCreated}</span>
            </Space>
            {restoreResult.warnings?.length > 0 && (
              <Alert
                style={{ marginTop: 12 }}
                type="warning"
                showIcon
                message={`${restoreResult.warnings.length} warning(s)`}
                description={
                  <ul style={{ marginBottom: 0, paddingLeft: 20 }}>
                    {restoreResult.warnings
                      .slice(0, 8)
                      .map((w: string, i: number) => (
                        <li key={i}>{w}</li>
                      ))}
                    {restoreResult.warnings.length > 8 && (
                      <li>
                        … and {restoreResult.warnings.length - 8} more
                      </li>
                    )}
                  </ul>
                }
              />
            )}
          </>
        )}
      </Modal>
    </div>
  );
}
