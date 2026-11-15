import clsx from 'clsx';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { useParams } from 'next/navigation';
import styled from 'styled-components';
import { Popover, Tooltip } from 'antd';
import { Path } from '@/utils/enum';
import FundViewOutlined from '@ant-design/icons/FundViewOutlined';
import FileTextOutlined from '@ant-design/icons/FileTextOutlined';
import ApartmentOutlined from '@ant-design/icons/ApartmentOutlined';
import DeploymentUnitOutlined from '@ant-design/icons/DeploymentUnitOutlined';
import MessageOutlined from '@ant-design/icons/MessageOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import SidebarTree, {
  StyledTreeNodeLink,
  useSidebarTreeState,
} from './SidebarTree';
import ThreadTree, { ThreadData } from './home/ThreadTree';

export interface Props {
  data: {
    threads: ThreadData[];
  };
  onSelect: (selectKeys) => void;
  onDelete: (id: string) => Promise<void>;
  onRename: (id: string, newName: string) => Promise<void>;
  onRefresh?: (id: string) => Promise<void>;
  onOpenThreadSettings?: (id: string) => void;
  collapsed?: boolean;
}

const RailNav = styled.nav`
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 0;
  gap: 4px;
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

const railItemStyle = (active: boolean) => `
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  padding: 0;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  color: ${active ? 'var(--geekblue-7)' : 'var(--gray-8)'};
  background: ${active ? 'var(--geekblue-1)' : 'transparent'};
  font-size: 18px;
  transition:
    background-color 150ms ease-out,
    color 150ms ease-out;

  &:hover {
    background: var(--gray-4);
    color: var(--gray-10);
  }

  &:focus-visible {
    outline: 2px solid var(--sidebar-selected-bg);
    outline-offset: 2px;
  }
`;

const RailButton = styled.button<{ $active?: boolean }>`
  ${(p) => railItemStyle(!!p.$active)}
`;

const RailDivider = styled.div`
  width: 28px;
  height: 1px;
  margin: 6px 0;
  background: var(--sidebar-border);
`;

// Threads flyout shown from the collapsed rail. Same tree (groups, rename,
// delete, settings) as the expanded sidebar, on the sidebar's colours.
const FlyoutBody = styled.div`
  width: 300px;
  max-height: calc(100vh - 140px);
  overflow-y: auto;
  padding-bottom: 8px;
`;

// Header label for the "Reports" parent group in the expanded sidebar.
// Non-clickable; the two children (Dash / Full) are the actual links.
const ReportsHeader = styled.div`
  display: flex;
  align-items: center;
  padding: 6px 12px 4px 16px;
  margin-top: 16px;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--gray-7);
  user-select: none;
`;

// Indented child link variant for sub-items under a header. Tightens the
// top margin and shifts the content right so the visual hierarchy reads
// "Reports > Dash / Full".
const ChildTreeNodeLink = styled(StyledTreeNodeLink)`
  margin-top: 2px;
  padding-left: 28px;
`;

export const StyledSidebarTree = styled(SidebarTree)`
  .adm-treeNode {
    &.adm-treeNode__thread {
      padding: 0px 16px 0px 4px !important;

      .ant-tree-title {
        flex-grow: 1;
        display: inline-flex;
        align-items: center;
        span:first-child,
        .adm-treeTitle__title {
          flex-grow: 1;
        }
      }
    }
  }
`;

export default function Home(props: Props) {
  const {
    data,
    onSelect,
    onRename,
    onDelete,
    onRefresh,
    onOpenThreadSettings,
    collapsed = false,
  } = props;
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const { threads } = data;

  const {
    treeSelectedKeys,
    setTreeSelectedKeys,
    treeExpandKeys,
    setTreeExpandKeys,
  } = useSidebarTreeState();
  // Collapsed-rail threads flyout. Declared before the collapsed early
  // return so the hook order is the same in both modes.
  const [threadsFlyoutOpen, setThreadsFlyoutOpen] = useState(false);

  useEffect(() => {
    if (!collapsed) setThreadsFlyoutOpen(false);
  }, [collapsed]);

  useEffect(() => {
    params?.id && setTreeSelectedKeys([params.id] as string[]);
  }, [params?.id]);

  // Restore persisted expanded groups on first mount
  useEffect(() => {
    try {
      const raw =
        typeof window !== 'undefined'
          ? window.localStorage.getItem('sidebar:home:expandedKeys')
          : null;
      if (raw) {
        const keys = JSON.parse(raw);
        if (Array.isArray(keys)) setTreeExpandKeys(keys);
      }
    } catch {}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onDeleteThread = async (threadId: string) => {
    try {
      await onDelete(threadId);
      if (params?.id == threadId) {
        router.push(Path.Home);
      }
    } catch (error) {
      console.error(error);
    }
  };

  const onTreeSelect = (selectedKeys: React.Key[], _info: any) => {
    // prevent deselected
    if (selectedKeys.length === 0) return;

    setTreeSelectedKeys(selectedKeys);
    onSelect(selectedKeys);
  };

  const onTreeExpand = (expandedKeys: React.Key[]) => {
    setTreeExpandKeys(expandedKeys);
    try {
      if (typeof window !== 'undefined') {
        window.localStorage.setItem(
          'sidebar:home:expandedKeys',
          JSON.stringify(expandedKeys),
        );
      }
    } catch {}
  };

  const dashReportsEnabled =
    process.env.NEXT_PUBLIC_REPORTS_TAB_ENABLED === 'true';
  const fullReportsEnabled =
    process.env.NEXT_PUBLIC_FULL_REPORTS_PAGE_ENABLED === 'true';
  const drillDownsEnabled =
    process.env.NEXT_PUBLIC_DRILL_DOWNS_PAGE_ENABLED === 'true';
  const supplyChainEnabled =
    process.env.NEXT_PUBLIC_SUPPLY_CHAIN_ENABLED === 'true';

  if (collapsed) {
    return (
      <RailNav>
        <Tooltip title="Dashboard" placement="right">
          <RailLink
            href={Path.HomeDashboard}
            $active={router.pathname === Path.HomeDashboard}
            aria-label="Dashboard"
          >
            <FundViewOutlined />
          </RailLink>
        </Tooltip>
        {supplyChainEnabled && (
          <Tooltip title="Supply Chain" placement="right">
            <RailLink
              href={Path.HomeSupplyChain}
              $active={router.pathname === Path.HomeSupplyChain}
              aria-label="Supply Chain"
            >
              <DeploymentUnitOutlined />
            </RailLink>
          </Tooltip>
        )}
        {dashReportsEnabled && (
          <Tooltip title="Dash Reports" placement="right">
            <RailLink
              href={Path.HomeReports}
              $active={router.pathname === Path.HomeReports}
              aria-label="Dash Reports"
            >
              <FileTextOutlined />
            </RailLink>
          </Tooltip>
        )}
        {fullReportsEnabled && (
          <Tooltip title="Full Reports" placement="right">
            <RailLink
              href={Path.HomeFullReports}
              $active={router.pathname === Path.HomeFullReports}
              aria-label="Full Reports"
            >
              <FileTextOutlined />
            </RailLink>
          </Tooltip>
        )}
        {drillDownsEnabled && (
          <Tooltip title="Drill Downs" placement="right">
            <RailLink
              href={Path.HomeDrillDowns}
              $active={router.pathname === Path.HomeDrillDowns}
              aria-label="Drill Downs"
            >
              <ApartmentOutlined />
            </RailLink>
          </Tooltip>
        )}
        <RailDivider />
        <Tooltip title="New thread" placement="right">
          <RailButton
            type="button"
            aria-label="New thread"
            onClick={() => router.push(Path.Home)}
          >
            <PlusOutlined />
          </RailButton>
        </Tooltip>
        <Popover
          open={threadsFlyoutOpen}
          onOpenChange={setThreadsFlyoutOpen}
          trigger="click"
          placement="rightTop"
          arrow={false}
          title={`Threads (${threads.length})`}
          overlayInnerStyle={{
            background: 'var(--sidebar-bg)',
            color: 'var(--sidebar-text)',
            padding: '8px 0 0',
          }}
          content={
            <FlyoutBody>
              <ThreadTree
                threads={threads}
                selectedKeys={treeSelectedKeys}
                onSelect={(keys, info) => {
                  onTreeSelect(keys, info);
                  // Group headers are not navigable; only close on a thread.
                  if (keys.length && info?.node?.isLeaf) {
                    setThreadsFlyoutOpen(false);
                  }
                }}
                onRename={onRename}
                onDeleteThread={onDeleteThread}
                onRefresh={onRefresh}
                onOpenThreadSettings={(id) => {
                  setThreadsFlyoutOpen(false);
                  onOpenThreadSettings?.(id);
                }}
                expandedKeys={treeExpandKeys}
                onExpand={onTreeExpand}
              />
            </FlyoutBody>
          }
        >
          <Tooltip title={threadsFlyoutOpen ? '' : 'Threads'} placement="right">
            <RailButton
              type="button"
              aria-label="Threads"
              aria-expanded={threadsFlyoutOpen}
              $active={threadsFlyoutOpen || !!params?.id}
            >
              <MessageOutlined />
            </RailButton>
          </Tooltip>
        </Popover>
      </RailNav>
    );
  }

  return (
    <>
      <StyledTreeNodeLink
        className={clsx({
          'adm-treeNode--selected': router.pathname === Path.HomeDashboard,
        })}
        href={Path.HomeDashboard}
      >
        <FundViewOutlined className="mr-2" />
        <span className="text-medium">Dashboard</span>
      </StyledTreeNodeLink>
      {supplyChainEnabled && (
        <StyledTreeNodeLink
          className={clsx({
            'adm-treeNode--selected': router.pathname === Path.HomeSupplyChain,
          })}
          href={Path.HomeSupplyChain}
        >
          <DeploymentUnitOutlined className="mr-2" />
          <span className="text-medium">Supply Chain</span>
        </StyledTreeNodeLink>
      )}
      {(dashReportsEnabled || fullReportsEnabled || drillDownsEnabled) && (
        <>
          <ReportsHeader>
            <FileTextOutlined className="mr-2" />
            <span className="text-medium">Reports</span>
          </ReportsHeader>
          {dashReportsEnabled && (
            <ChildTreeNodeLink
              className={clsx({
                'adm-treeNode--selected': router.pathname === Path.HomeReports,
              })}
              href={Path.HomeReports}
            >
              <span className="text-medium">Dash</span>
            </ChildTreeNodeLink>
          )}
          {fullReportsEnabled && (
            <ChildTreeNodeLink
              className={clsx({
                'adm-treeNode--selected':
                  router.pathname === Path.HomeFullReports,
              })}
              href={Path.HomeFullReports}
            >
              <span className="text-medium">Full</span>
            </ChildTreeNodeLink>
          )}
          {drillDownsEnabled && (
            <ChildTreeNodeLink
              className={clsx({
                'adm-treeNode--selected':
                  router.pathname === Path.HomeDrillDowns,
              })}
              href={Path.HomeDrillDowns}
            >
              <span className="text-medium">Drill Downs</span>
            </ChildTreeNodeLink>
          )}
        </>
      )}
      <ThreadTree
        threads={threads}
        selectedKeys={treeSelectedKeys}
        onSelect={onTreeSelect}
        onRename={onRename}
        onDeleteThread={onDeleteThread}
        onRefresh={onRefresh}
        onOpenThreadSettings={onOpenThreadSettings}
        expandedKeys={treeExpandKeys}
        onExpand={onTreeExpand}
      />
    </>
  );
}
