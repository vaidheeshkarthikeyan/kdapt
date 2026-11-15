import { useState } from 'react';
import { useRouter } from 'next/router';
import { Avatar, Dropdown, Tag } from 'antd';
import type { MenuProps } from 'antd';
import styled from 'styled-components';
import KeyOutlined from '@ant-design/icons/KeyOutlined';
import LogoutOutlined from '@ant-design/icons/LogoutOutlined';
import ChangePasswordModal from '@/components/auth/ChangePasswordModal';
import { useAuth } from '@/contexts/AuthContext';

// Personal account menu in the top-right of the header (change password,
// sign out). Workspace settings stay in the sidebar.

const AvatarButton = styled.button`
  display: inline-flex;
  align-items: center;
  padding: 0;
  border: none;
  background: transparent;
  cursor: pointer;
  border-radius: 50%;
  line-height: 1;

  &:focus-visible {
    outline: 2px solid #ffffff;
    outline-offset: 2px;
  }

  .ant-avatar {
    background: rgba(255, 255, 255, 0.18);
    border: 1px solid rgba(255, 255, 255, 0.35);
    color: #ffffff;
    font-weight: 600;
    transition: background-color 150ms ease-out;
  }

  &:hover .ant-avatar {
    background: rgba(255, 255, 255, 0.3);
  }
`;

const MenuPanel = styled.div`
  background: var(--ant-color-bg-elevated, #ffffff);
  border-radius: 8px;
  box-shadow:
    0 6px 16px 0 rgba(0, 0, 0, 0.08),
    0 3px 6px -4px rgba(0, 0, 0, 0.12),
    0 9px 28px 8px rgba(0, 0, 0, 0.05);

  .ant-dropdown-menu {
    box-shadow: none;
    border-top: 1px solid var(--gray-4);
    border-radius: 0 0 8px 8px;
  }
`;

const MenuHeader = styled.div`
  padding: 10px 16px 8px;
  max-width: 280px;

  .user-name {
    font-weight: 600;
    color: var(--gray-10);
  }
  .user-email {
    font-size: 12px;
    color: var(--gray-7);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
`;

function initials(fullName: string | null | undefined, email: string) {
  const parts = (fullName || '').trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  if (parts.length === 1) return parts[0][0].toUpperCase();
  return (email || '?').slice(0, 1).toUpperCase();
}

export default function UserMenu() {
  const router = useRouter();
  const { user, authRequired, providers, logout } = useAuth();
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);

  if (!authRequired || !user) return null;

  // Password changes only apply to email/password sign-in.
  const canChangePassword = providers?.some((p) => p.id === 'local');

  const items: MenuProps['items'] = [
    ...(canChangePassword
      ? [
          {
            key: 'change-password',
            icon: <KeyOutlined />,
            label: 'Change password',
            onClick: () => setChangePasswordOpen(true),
          },
        ]
      : []),
    {
      key: 'sign-out',
      icon: <LogoutOutlined />,
      label: 'Sign out',
      onClick: async () => {
        await logout();
        router.replace('/login');
      },
    },
  ];

  return (
    <>
      <Dropdown
        menu={{ items }}
        trigger={['click']}
        placement="bottomRight"
        overlayStyle={{ minWidth: 220 }}
        dropdownRender={(menu) => (
          <MenuPanel>
            <MenuHeader>
              <div className="user-name">
                {user.fullName || user.email}
                {user.isAdmin && (
                  <Tag color="geekblue" style={{ marginLeft: 8 }}>
                    Admin
                  </Tag>
                )}
              </div>
              {user.fullName && <div className="user-email">{user.email}</div>}
            </MenuHeader>
            {menu}
          </MenuPanel>
        )}
      >
        <AvatarButton
          type="button"
          aria-label={`Account menu for ${user.email}`}
          title={user.email}
        >
          <Avatar size={32}>{initials(user.fullName, user.email)}</Avatar>
        </AvatarButton>
      </Dropdown>
      <ChangePasswordModal
        visible={changePasswordOpen}
        onClose={() => setChangePasswordOpen(false)}
      />
    </>
  );
}
