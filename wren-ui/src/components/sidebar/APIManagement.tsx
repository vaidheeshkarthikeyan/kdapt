import Link from 'next/link';
import { useRouter } from 'next/router';
import styled from 'styled-components';
import { Tooltip } from 'antd';
import { Path, MENU_KEY } from '@/utils/enum';
import { OpenInNewIcon } from '@/utils/icons';
import ApiOutlined from '@ant-design/icons/ApiOutlined';
import ReadOutlined from '@ant-design/icons/ReadOutlined';
import SidebarMenu from '@/components/sidebar/SidebarMenu';

const Layout = styled.div`
  padding: 16px 0;
  position: absolute;
  z-index: 1;
  left: 0;
  top: 0;
  width: 100%;
  background-color: var(--gray-2);
  overflow: hidden;
`;

const RailNav = styled.nav`
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 0;
  gap: 4px;
  position: absolute;
  z-index: 1;
  left: 0;
  top: 0;
  width: 100%;
  background-color: var(--gray-2);
`;

const RailLink = styled(Link)<{ $active: boolean }>`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 8px;
  color: ${(p) => (p.$active ? 'var(--geekblue-7)' : 'var(--gray-8)')};
  background: ${(p) => (p.$active ? 'var(--geekblue-1)' : 'transparent')};
  font-size: 18px;
  transition:
    background-color 150ms ease-out,
    color 150ms ease-out;

  &:hover {
    background: var(--gray-4);
    color: var(--gray-10);
  }
`;

const MENU_KEY_MAP = {
  [Path.APIManagementHistory]: MENU_KEY.API_HISTORY,
};

const linkStyle = { color: 'inherit', transition: 'none' };

interface Props {
  collapsed?: boolean;
}

export default function APIManagement({ collapsed = false }: Props = {}) {
  const router = useRouter();

  if (collapsed) {
    return (
      <RailNav>
        <Tooltip title="API history" placement="right">
          <RailLink
            href={Path.APIManagementHistory}
            $active={router.pathname === Path.APIManagementHistory}
            aria-label="API history"
          >
            <ApiOutlined />
          </RailLink>
        </Tooltip>
        <Tooltip title="API reference" placement="right">
          <RailLink
            href="https://wrenai.readme.io/reference/sql-generation"
            target="_blank"
            rel="noopener noreferrer"
            $active={false}
            aria-label="API reference"
          >
            <ReadOutlined />
          </RailLink>
        </Tooltip>
      </RailNav>
    );
  }

  const menuItems = [
    {
      'data-guideid': 'api-history',
      label: (
        <Link style={linkStyle} href={Path.APIManagementHistory}>
          API history
        </Link>
      ),
      icon: <ApiOutlined />,
      key: MENU_KEY.API_HISTORY,
      className: 'pl-4',
    },
    {
      label: (
        <Link
          className="gray-8 d-inline-flex align-center"
          href="https://wrenai.readme.io/reference/sql-generation"
          target="_blank"
          rel="noopener noreferrer"
        >
          API reference
          <OpenInNewIcon className="ml-1" />
        </Link>
      ),
      icon: <ReadOutlined />,
      key: MENU_KEY.API_REFERENCE,
      className: 'pl-4',
    },
  ];

  return (
    <Layout>
      <SidebarMenu
        items={menuItems}
        selectedKeys={MENU_KEY_MAP[router.pathname]}
      />
    </Layout>
  );
}
