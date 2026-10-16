import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/router';
import { Button, Tooltip } from 'antd';
import styled from 'styled-components';
import { Path } from '@/utils/enum';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import MenuFoldOutlined from '@ant-design/icons/MenuFoldOutlined';
import MenuUnfoldOutlined from '@ant-design/icons/MenuUnfoldOutlined';
import KeyOutlined from '@ant-design/icons/KeyOutlined';
import ChangePasswordModal from '@/components/auth/ChangePasswordModal';
import Home, { Props as HomeSidebarProps } from './Home';
import Modeling, { Props as ModelingSidebarProps } from './Modeling';
import Knowledge from './Knowledge';
import APIManagement from './APIManagement';
import ModelSetSwitcher from './ModelSetSwitcher';
import { useAuth } from '@/contexts/AuthContext';
// import LearningSection from '@/components/learning';

const Layout = styled.div`
  position: relative;
  height: 100%;
  /* KDAPT Option-A palette: subtle teal-tinted sidebar that ties into the
     header gradient and visually separates from the white workspace. */
  background-color: var(--sidebar-bg);
  color: var(--sidebar-text);
  padding-bottom: 12px;
  overflow-x: hidden;
  box-shadow: var(--sidebar-shadow);
`;

const Content = styled.div`
  position: relative;
  flex-grow: 1;
  overflow-y: auto;
`;

const MenuHeader = styled.div<{ $collapsed: boolean }>`
  display: flex;
  align-items: center;
  justify-content: ${(p) => (p.$collapsed ? 'center' : 'space-between')};
  padding: ${(p) => (p.$collapsed ? '10px 0' : '10px 12px 10px 16px')};
  border-bottom: 1px solid var(--sidebar-border);
  min-height: 44px;
  flex-shrink: 0;
`;

const MenuHeaderTitle = styled.span`
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--sidebar-section-header);
`;

const CollapseToggle = styled.button`
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  border-radius: 8px;
  border: 1px solid var(--sidebar-control-border);
  background: var(--sidebar-control-bg);
  color: var(--sidebar-text);
  cursor: pointer;
  transition:
    background-color 150ms ease-out,
    color 150ms ease-out,
    border-color 150ms ease-out;

  &:hover {
    background: var(--sidebar-hover);
    color: var(--sidebar-selected-bg);
    border-color: var(--sidebar-selected-bg);
  }

  &:focus-visible {
    outline: 2px solid var(--sidebar-selected-bg);
    outline-offset: 2px;
  }
`;

const StyledButton = styled(Button)`
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  text-align: left;
  padding-left: 16px;
  padding-right: 16px;
  color: var(--sidebar-text) !important;
  border-radius: 0;

  > span {
    text-align: left;
  }

  &:hover,
  &:focus {
    background-color: var(--sidebar-hover);
  }
`;

const IconButton = styled(Button)`
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  margin: 4px auto;
  padding: 0;
  color: var(--sidebar-text) !important;
  border-radius: 8px;

  &:hover,
  &:focus {
    background-color: var(--sidebar-hover);
  }

  .anticon {
    font-size: 18px;
  }
`;

const FooterWrapper = styled.div<{ $collapsed: boolean }>`
  border-top: 1px solid var(--sidebar-border);
  padding-top: 8px;
  ${(p) =>
    p.$collapsed &&
    `
      display: flex;
      flex-direction: column;
      align-items: center;
    `}
`;

type Props = (ModelingSidebarProps | HomeSidebarProps) & {
  onOpenSettings?: () => void;
  onToggleCollapse?: () => void;
  collapsed?: boolean;
};

const DynamicSidebar = (
  props: Props & {
    pathname: string;
  },
) => {
  const { pathname, collapsed, ...restProps } = props;

  const getContent = () => {
    if (pathname.startsWith(Path.Home)) {
      return (
        <Home {...(restProps as HomeSidebarProps)} collapsed={collapsed} />
      );
    }

    if (pathname.startsWith(Path.Modeling)) {
      return (
        <Modeling
          {...(restProps as ModelingSidebarProps)}
          collapsed={collapsed}
        />
      );
    }

    if (pathname.startsWith(Path.Knowledge)) {
      return <Knowledge collapsed={collapsed} />;
    }

    if (pathname.startsWith(Path.APIManagement)) {
      return <APIManagement collapsed={collapsed} />;
    }

    return null;
  };

  return <Content>{getContent()}</Content>;
};

export default function Sidebar(props: Props) {
  const { onOpenSettings, onToggleCollapse, collapsed = false } = props;
  const router = useRouter();
  const { user, authRequired, providers, logout } = useAuth();
  // Password changes only apply to email/password sign-in.
  const canChangePassword =
    authRequired && user && providers?.some((p) => p.id === 'local');
  const [changePasswordOpen, setChangePasswordOpen] = useState(false);

  const onSettingsClick = (event) => {
    onOpenSettings && onOpenSettings();
    event.target.blur();
  };

  const onLogoutClick = async (event) => {
    event.target.blur();
    await logout();
    router.replace('/login');
  };

  return (
    <Layout className="d-flex flex-column">
      <MenuHeader $collapsed={collapsed}>
        {!collapsed && <MenuHeaderTitle>Menu Options</MenuHeaderTitle>}
        <Tooltip
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          placement="right"
        >
          <CollapseToggle
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
          </CollapseToggle>
        </Tooltip>
      </MenuHeader>
      <ModelSetSwitcher collapsed={collapsed} />
      <DynamicSidebar {...props} pathname={router.pathname} />
      {/* <LearningSection /> */}
      <FooterWrapper $collapsed={collapsed}>
        {collapsed ? (
          <>
            <Tooltip title="Settings" placement="right">
              <IconButton
                type="text"
                onClick={onSettingsClick}
                aria-label="Settings"
              >
                <SettingOutlined />
              </IconButton>
            </Tooltip>
            {canChangePassword && (
              <Tooltip title="Change password" placement="right">
                <IconButton
                  type="text"
                  onClick={() => setChangePasswordOpen(true)}
                  aria-label="Change password"
                >
                  <KeyOutlined />
                </IconButton>
              </Tooltip>
            )}
            {authRequired && user && (
              <Tooltip title={`Sign out ${user.email}`} placement="right">
                <IconButton
                  type="text"
                  onClick={onLogoutClick}
                  aria-label="Sign out"
                >
                  <span style={{ fontSize: 14, fontWeight: 600 }}>
                    {user.email.slice(0, 1).toUpperCase()}
                  </span>
                </IconButton>
              </Tooltip>
            )}
            <Tooltip title="KDAPT" placement="right">
              <IconButton
                type="text"
                aria-label="KDAPT"
                href="https://www.kdapt.com"
                target="_blank"
                rel="noopener noreferrer"
                data-ph-capture="true"
                data-ph-capture-attribute-name="cta_go_to_kdapt"
              >
                <img
                  src="/KDAPT.ico"
                  alt="KDAPT"
                  style={{ width: 18, height: 18 }}
                />
              </IconButton>
            </Tooltip>
          </>
        ) : (
          <>
            <StyledButton type="text" block onClick={onSettingsClick}>
              <SettingOutlined className="text-md" />
              Settings
            </StyledButton>
            {canChangePassword && (
              <StyledButton
                type="text"
                block
                onClick={() => setChangePasswordOpen(true)}
              >
                <KeyOutlined className="text-md" />
                Change password
              </StyledButton>
            )}
            {authRequired && user && (
              <StyledButton type="text" block onClick={onLogoutClick}>
                <span className="mr-2" style={{ fontSize: 16 }}>
                  ↩
                </span>
                Sign out ({user.email})
              </StyledButton>
            )}
            <StyledButton type="text" block>
              <Link
                className="d-flex align-center"
                style={{ width: '100%', justifyContent: 'flex-start' }}
                href="https://www.kdapt.com"
                target="_blank"
                rel="noopener noreferrer"
                data-ph-capture="true"
                data-ph-capture-attribute-name="cta_go_to_kdapt"
              >
                <img
                  src="/KDAPT.ico"
                  alt="KDAPT"
                  className="mr-2"
                  style={{ width: 16, height: 16 }}
                />{' '}
                KDAPT
              </Link>
            </StyledButton>
          </>
        )}
      </FooterWrapper>
      <ChangePasswordModal
        visible={changePasswordOpen}
        onClose={() => setChangePasswordOpen(false)}
      />
    </Layout>
  );
}
