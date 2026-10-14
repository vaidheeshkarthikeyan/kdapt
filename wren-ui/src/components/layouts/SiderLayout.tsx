import { Layout } from 'antd';
import styled, { css } from 'styled-components';
import SimpleLayout from '@/components/layouts/SimpleLayout';
import Sidebar from '@/components/sidebar';
import Settings from '@/components/settings';
import PageHeader from '@/components/PageHeader';
import useModalAction from '@/hooks/useModalAction';
import useSidebarCollapse from '@/hooks/useSidebarCollapse';

const { Sider } = Layout;

const siderHeight = css`
  height: calc(100vh - 56px);
  overflow: visible;
`;

const StyledContentLayout = styled(Layout)<{ color?: string }>`
  position: relative;
  height: calc(100vh - 56px);
  ${(props) => props.color && `background-color: var(--${props.color});`}
`;

const ContentBody = styled.div`
  flex: 1;
  min-height: 0;
  overflow: auto;
`;

const StyledSider = styled(Sider)`
  ${siderHeight}

  .ant-layout-sider-children {
    position: relative;
    height: 100%;
  }
`;

type Props = React.ComponentProps<typeof SimpleLayout> & {
  sidebar?: React.ComponentProps<typeof Sidebar>;
  color?: string;
  headerTitle?: React.ReactNode;
  headerSubtitle?: React.ReactNode;
  headerActions?: React.ReactNode;
};

export default function SiderLayout(props: Props) {
  const {
    sidebar,
    loading,
    color,
    headerTitle,
    headerSubtitle,
    headerActions,
  } = props;
  const settings = useModalAction();
  const { collapsed, toggle } = useSidebarCollapse();
  const showPageHeader = Boolean(headerTitle);

  return (
    <SimpleLayout loading={loading}>
      <Layout className="adm-layout">
        <StyledSider
          width={280}
          collapsedWidth={64}
          collapsed={collapsed}
          trigger={null}
          breakpoint="lg"
        >
          <Sidebar
            {...sidebar}
            collapsed={collapsed}
            onToggleCollapse={toggle}
            onOpenSettings={settings.openModal}
          />
        </StyledSider>
        <StyledContentLayout color={color}>
          {showPageHeader && (
            <PageHeader
              title={headerTitle}
              subtitle={headerSubtitle}
              actions={headerActions}
            />
          )}
          <ContentBody>{props.children}</ContentBody>
        </StyledContentLayout>
      </Layout>
      <Settings {...settings.state} onClose={settings.closeModal} />
    </SimpleLayout>
  );
}
