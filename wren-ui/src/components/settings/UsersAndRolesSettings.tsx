import { useMemo, useState } from 'react';
import {
  Alert,
  Avatar,
  Button,
  Empty,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Spin,
  Switch,
  Tag,
  Tooltip,
  Typography,
  message,
} from 'antd';
import styled from 'styled-components';
import {
  CloseOutlined,
  DeleteOutlined,
  PlusOutlined,
  SearchOutlined,
  UserAddOutlined,
} from '@ant-design/icons';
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

// Role order (most access first) and tag colors.
const ROLE_ORDER = ['ADMIN', 'MODELER', 'ANALYST', 'EXPLORER'];
const ROLE_COLOR: Record<string, string> = {
  ADMIN: 'gold',
  MODELER: 'purple',
  ANALYST: 'blue',
  EXPLORER: 'green',
};

// "Hospitality (Opera + Simphony + SAP B1)" -> "Hospitality"
const shortModelName = (name: string) => name.split(' (')[0];

const initials = (row: { fullName?: string | null; email: string }) => {
  const source = row.fullName?.trim() || row.email;
  const parts = source.split(/[\s.@_-]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? '') + (parts[1]?.[0] ?? '')).toUpperCase();
};

const Toolbar = styled.div`
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 12px;
`;

const UserCard = styled.div`
  border: 1px solid var(--gray-4);
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 10px;
  background: var(--gray-1);
`;

const CardHeader = styled.div`
  display: flex;
  align-items: center;
  gap: 12px;
`;

const Identity = styled.div`
  flex: 1;
  min-width: 0;
  .name {
    font-weight: 600;
    color: var(--gray-10);
  }
  .email {
    color: var(--gray-7);
    font-size: 13px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
`;

const RoleBlock = styled.div`
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--gray-4);
  display: flex;
  flex-direction: column;
  gap: 6px;
`;

const RoleLine = styled.div`
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px;
  .role-tag {
    min-width: 78px;
    text-align: center;
    margin-right: 2px;
  }
`;

const ModelChip = styled.span`
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 8px;
  border-radius: 10px;
  background: var(--gray-3);
  color: var(--gray-9);
  font-size: 12px;
  line-height: 20px;
  .remove {
    font-size: 10px;
    color: var(--gray-6);
    cursor: pointer;
  }
  .remove:hover {
    color: var(--red-5);
  }
`;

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

  const [search, setSearch] = useState('');
  const visibleUsers = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return users;
    return users.filter(
      (u) =>
        u.email.toLowerCase().includes(q) ||
        (u.fullName ?? '').toLowerCase().includes(q),
    );
  }, [users, search]);

  // role -> its models for one user, roles in ROLE_ORDER
  const groupRoles = (row: UserRow) => {
    const byRole = new Map<string, number[]>();
    for (const r of row.roles) {
      byRole.set(r.roleName, [...(byRole.get(r.roleName) ?? []), r.projectId]);
    }
    const rank = (role: string) => {
      const i = ROLE_ORDER.indexOf(role);
      return i === -1 ? ROLE_ORDER.length : i;
    };
    return [...byRole.entries()].sort(([a], [b]) => rank(a) - rank(b));
  };

  const renderUser = (row: UserRow) => {
    const isSelf = row.id === currentUser?.id;
    const grouped = groupRoles(row);
    return (
      <UserCard key={row.id}>
        <CardHeader>
          <Avatar
            style={{
              background: row.isAdmin ? 'var(--gold-6)' : 'var(--geekblue-6)',
              flex: 'none',
            }}
          >
            {initials(row)}
          </Avatar>
          <Identity>
            <div className="name">
              {row.fullName || row.email}
              {isSelf && (
                <Typography.Text type="secondary" style={{ fontWeight: 400 }}>
                  {' '}
                  (you)
                </Typography.Text>
              )}
            </div>
            {row.fullName && (
              <div className="email" title={row.email}>
                {row.email}
              </div>
            )}
          </Identity>
          {row.isAdmin && <Tag color="gold">Admin</Tag>}
          {row.status !== 'ACTIVE' && <Tag color="red">{row.status}</Tag>}
          <Button
            size="small"
            icon={<PlusOutlined />}
            onClick={() => setAssignFor(row)}
          >
            Role
          </Button>
          <Popconfirm
            title="Delete this user?"
            description="Removes from KDAPT login and all role assignments."
            okText="Delete"
            okButtonProps={{ danger: true }}
            onConfirm={() => onDeleteUser(row)}
            disabled={isSelf}
          >
            <Tooltip
              title={
                isSelf ? "You can't delete your own account" : 'Delete user'
              }
            >
              <Button
                type="text"
                danger
                size="small"
                icon={<DeleteOutlined />}
                disabled={isSelf}
              />
            </Tooltip>
          </Popconfirm>
        </CardHeader>

        <RoleBlock>
          {row.isAdmin && (
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              Admin: full access to every model, whatever the roles below.
            </Typography.Text>
          )}
          {grouped.length === 0 && !row.isAdmin && (
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              No model access yet. Add a role to let this user in.
            </Typography.Text>
          )}
          {grouped.map(([roleName, projectIds]) => (
            <RoleLine key={roleName}>
              <Tag
                color={ROLE_COLOR[roleName] ?? 'default'}
                className="role-tag"
              >
                {roleName}
              </Tag>
              {projectIds.map((pid) => {
                const full = modelMap.get(pid) ?? `Model #${pid}`;
                return (
                  <Tooltip key={pid} title={full}>
                    <ModelChip>
                      {shortModelName(full)}
                      <Popconfirm
                        title={`Remove ${roleName} on ${shortModelName(full)}?`}
                        okText="Remove"
                        okButtonProps={{ danger: true }}
                        onConfirm={() => onRemoveRole(row.id, pid)}
                      >
                        <CloseOutlined className="remove" />
                      </Popconfirm>
                    </ModelChip>
                  </Tooltip>
                );
              })}
            </RoleLine>
          ))}
        </RoleBlock>
      </UserCard>
    );
  };

  return (
    <div style={{ padding: 24 }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 16,
          marginBottom: 16,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <Typography.Title level={5} style={{ margin: 0 }}>
            Users & Roles
          </Typography.Title>
          <Typography.Text type="secondary">
            Roles are given per model. Explorer: browse and ask. Analyst: also
            save and share. Modeler: also edit the model and knowledge.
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

      <Toolbar>
        <Input
          allowClear
          prefix={<SearchOutlined className="gray-6" />}
          placeholder="Search by name or email"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Typography.Text type="secondary" style={{ whiteSpace: 'nowrap' }}>
          {visibleUsers.length} of {users.length} users
        </Typography.Text>
      </Toolbar>

      {loading && users.length === 0 ? (
        <Spin style={{ display: 'block', margin: '40px auto' }} />
      ) : visibleUsers.length === 0 ? (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description={search ? 'No users match' : 'No users yet'}
        />
      ) : (
        visibleUsers.map(renderUser)
      )}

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
        title={assignFor ? `Assign role to ${assignFor.email}` : 'Assign role'}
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
          <Form.Item label="Role" name="roleName" rules={[{ required: true }]}>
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
