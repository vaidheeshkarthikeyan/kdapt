import { useState } from 'react';
import {
  Alert,
  Button,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from 'antd';
import { DeleteOutlined, UserAddOutlined } from '@ant-design/icons';
import { gql, useMutation, useQuery } from '@apollo/client';
import { useAuth } from '@/contexts/AuthContext';

const LIST_USERS = gql`
  query SettingsListUsers {
    listUsers {
      id
      externalId
      email
      fullName
      isAdmin
      status
      roles {
        projectId
        roleName
      }
    }
    listRoles {
      id
      name
      description
    }
    listModelSets {
      id
      displayName
    }
  }
`;

const INVITE = gql`
  mutation SettingsInviteUser($data: InviteUserInput!) {
    inviteUser(data: $data) {
      id
      email
    }
  }
`;

const ASSIGN = gql`
  mutation SettingsAssignRole($data: AssignRoleInput!) {
    assignRole(data: $data) {
      id
      userId
      projectId
      roleName
    }
  }
`;

const REMOVE = gql`
  mutation SettingsRemoveRole($where: RemoveRoleWhereInput!) {
    removeRole(where: $where)
  }
`;

const DELETE_USER = gql`
  mutation SettingsDeleteUser($where: UserWhereInput!) {
    deleteUser(where: $where)
  }
`;

interface UserRow {
  id: number;
  externalId: string;
  email: string;
  fullName?: string | null;
  isAdmin: boolean;
  status: string;
  roles: { projectId: number; roleName: string }[];
}

interface RoleOption {
  id: number;
  name: string;
  description?: string;
}

interface ModelOption {
  id: number;
  displayName: string;
}

export default function UsersAndRolesSettings() {
  const { user: currentUser } = useAuth();
  const { data, loading, refetch } = useQuery(LIST_USERS, {
    fetchPolicy: 'cache-and-network',
  });
  const [inviteOpen, setInviteOpen] = useState(false);
  const [assignFor, setAssignFor] = useState<UserRow | null>(null);
  const [form] = Form.useForm();
  const [assignForm] = Form.useForm();

  const [inviteMutation, inviteState] = useMutation(INVITE);
  const [assignMutation, assignState] = useMutation(ASSIGN);
  const [removeMutation] = useMutation(REMOVE);
  const [deleteUserMutation] = useMutation(DELETE_USER);

  const users: UserRow[] = data?.listUsers ?? [];
  const roles: RoleOption[] = data?.listRoles ?? [];
  const models: ModelOption[] = data?.listModelSets ?? [];

  const onInvite = async () => {
    try {
      const values = await form.validateFields();
      await inviteMutation({ variables: { data: values } });
      message.success(`Invited ${values.email}`);
      form.resetFields();
      setInviteOpen(false);
      await refetch();
    } catch (err: any) {
      if (err?.errorFields) return;
      message.error(err?.message ?? 'Invite failed');
    }
  };

  const onAssign = async () => {
    try {
      const values = await assignForm.validateFields();
      await assignMutation({
        variables: {
          data: {
            userId: assignFor!.id,
            projectId: values.projectId,
            roleName: values.roleName,
          },
        },
      });
      message.success('Role assigned');
      assignForm.resetFields();
      setAssignFor(null);
      await refetch();
    } catch (err: any) {
      if (err?.errorFields) return;
      message.error(err?.message ?? 'Assignment failed');
    }
  };

  const onRemoveRole = async (userId: number, projectId: number) => {
    try {
      await removeMutation({ variables: { where: { userId, projectId } } });
      message.success('Role removed');
      await refetch();
    } catch (err: any) {
      message.error(err?.message ?? 'Remove failed');
    }
  };

  const onDeleteUser = async (row: UserRow) => {
    try {
      await deleteUserMutation({ variables: { where: { id: row.id } } });
      message.success(`Deleted ${row.email}`);
      await refetch();
    } catch (err: any) {
      message.error(err?.message ?? 'Delete failed');
    }
  };

  const modelMap = new Map(models.map((m) => [m.id, m.displayName]));

  const columns = [
    {
      title: 'User',
      key: 'user',
      render: (_: any, row: UserRow) => (
        <Space direction="vertical" size={0}>
          <Typography.Text strong>{row.email}</Typography.Text>
          {row.fullName && (
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              {row.fullName}
            </Typography.Text>
          )}
        </Space>
      ),
    },
    {
      title: 'Status',
      key: 'status',
      width: 140,
      render: (_: any, row: UserRow) => (
        <Space size={4}>
          {row.isAdmin && <Tag color="gold">Admin</Tag>}
          <Tag color={row.status === 'ACTIVE' ? 'green' : 'red'}>
            {row.status}
          </Tag>
        </Space>
      ),
    },
    {
      title: 'Per-Model Roles',
      key: 'roles',
      render: (_: any, row: UserRow) =>
        row.roles.length === 0 ? (
          <Typography.Text type="secondary">No assignments</Typography.Text>
        ) : (
          <Space wrap>
            {row.roles.map((r) => (
              <Tag
                key={`${row.id}-${r.projectId}`}
                closable
                onClose={() => onRemoveRole(row.id, r.projectId)}
              >
                {modelMap.get(r.projectId) ?? `#${r.projectId}`} · {r.roleName}
              </Tag>
            ))}
          </Space>
        ),
    },
    {
      title: '',
      key: 'actions',
      width: 160,
      render: (_: any, row: UserRow) => (
        <Space>
          <Button size="small" onClick={() => setAssignFor(row)}>
            Assign role
          </Button>
          <Popconfirm
            title="Delete this user?"
            description="Removes from KDAPT login and all role assignments."
            okText="Delete"
            okButtonProps={{ danger: true }}
            onConfirm={() => onDeleteUser(row)}
            disabled={row.id === currentUser?.id}
          >
            <Tooltip
              title={
                row.id === currentUser?.id
                  ? "You can't delete your own account"
                  : 'Delete user'
              }
            >
              <Button
                type="text"
                danger
                size="small"
                icon={<DeleteOutlined />}
                disabled={row.id === currentUser?.id}
              />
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
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 16,
        }}
      >
        <div>
          <Typography.Title level={5} style={{ margin: 0 }}>
            Users & Roles
          </Typography.Title>
          <Typography.Text type="secondary">
            Admins manage all data. Modeler/Analyst/Explorer roles are assigned
            per Model and limit what each user can do.
          </Typography.Text>
        </div>
        <Button
          type="primary"
          icon={<UserAddOutlined />}
          onClick={() => setInviteOpen(true)}
        >
          Invite user
        </Button>
      </div>

      {!currentUser?.isAdmin && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 12 }}
          message="You need admin privileges to manage users and roles."
        />
      )}

      <Table
        rowKey="id"
        loading={loading}
        columns={columns as any}
        dataSource={users}
        pagination={false}
        size="middle"
      />

      <Modal
        title="Invite a user"
        open={inviteOpen}
        onCancel={() => setInviteOpen(false)}
        onOk={onInvite}
        okText="Invite"
        confirmLoading={inviteState.loading}
      >
        <Form form={form} layout="vertical">
          <Form.Item label="Full name" name="fullName">
            <Input autoFocus />
          </Form.Item>
          <Form.Item
            label="Email"
            name="email"
            rules={[{ required: true, type: 'email' }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            label="Initial password"
            name="password"
            rules={[{ required: true, min: 8 }]}
            tooltip="Share this with the user — they can change it after first login."
          >
            <Input.Password />
          </Form.Item>
          <Form.Item label="Admin" name="isAdmin" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={
          assignFor
            ? `Assign role to ${assignFor.email}`
            : 'Assign role'
        }
        open={assignFor !== null}
        onCancel={() => setAssignFor(null)}
        onOk={onAssign}
        okText="Assign"
        confirmLoading={assignState.loading}
      >
        <Form form={assignForm} layout="vertical">
          <Form.Item
            label="Model"
            name="projectId"
            rules={[{ required: true }]}
          >
            <Select
              placeholder="Pick a Model"
              options={models.map((m) => ({
                value: m.id,
                label: m.displayName,
              }))}
            />
          </Form.Item>
          <Form.Item
            label="Role"
            name="roleName"
            rules={[{ required: true }]}
          >
            <Select
              placeholder="Pick a role"
              options={roles.map((r) => ({
                value: r.name,
                label: r.description ? `${r.name} — ${r.description}` : r.name,
              }))}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
