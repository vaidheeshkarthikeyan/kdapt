import { useState, useEffect } from 'react';
import styled from 'styled-components';
import type { TreeDataNode as DataNode } from 'antd';
import { Path } from '@/utils/enum';
import { useParams, useRouter } from 'next/navigation';
import dynamic from 'next/dynamic';
const PlusOutlined = dynamic(
  () => import('@ant-design/icons').then((m) => m.PlusOutlined),
  { ssr: false },
);
import SidebarTree, {
  sidebarCommonStyle,
} from '@/components/sidebar/SidebarTree';
import {
  createTreeGroupNode,
  GroupActionButton,
} from '@/components/sidebar/utils';
import TreeTitle from './TreeTitle';

const StyledSidebarTree = styled(SidebarTree)`
  ${sidebarCommonStyle}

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

export interface ThreadData {
  id: string;
  name: string;
  group?: 'PINNED' | 'SCHEDULED' | 'DEFAULT' | 'ARCHIVED';
  // Rename / delete (owner or admin)
  canManage?: boolean;
  // Thread settings, refresh cache (owner or analyst+)
  canEdit?: boolean;
}

interface Props {
  threads: ThreadData[];
  selectedKeys: React.Key[];
  onSelect: (selectKeys: React.Key[], info: any) => void;
  onRename: (id: string, newName: string) => Promise<void>;
  onDeleteThread: (id: string) => Promise<void>;
  onRefresh?: (id: string) => Promise<void>;
  onOpenThreadSettings?: (id: string) => void;
  expandedKeys?: React.Key[];
  onExpand?: (expandedKeys: React.Key[]) => void;
}

export default function ThreadTree(props: Props) {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const {
    threads = [],
    selectedKeys,
    onSelect,
    onRename,
    onDeleteThread,
    onRefresh,
    onOpenThreadSettings,
  } = props;

  const makeGroupNode = (
    title: string,
    key: string,
    items: ThreadData[],
    options?: { showEmpty?: boolean },
  ) =>
    createTreeGroupNode({
      groupName: title,
      groupKey: key,
      actions: [],
      nestChildren: true,
      showEmpty: options?.showEmpty ?? true,
    })({
      quotaUsage: items.length,
      children: items.map((thread) => {
        const nodeKey = thread.id;
        return {
          className: 'adm-treeNode adm-treeNode__thread',
          id: nodeKey,
          isLeaf: true,
          key: nodeKey,
          title: (
            <TreeTitle
              id={nodeKey}
              title={thread.name}
              canManage={thread.canManage ?? true}
              canEdit={thread.canEdit ?? true}
              onRename={onRename}
              onDelete={onDeleteThread}
              onRefresh={onRefresh}
              onOpenThreadSettings={onOpenThreadSettings}
            />
          ),
        };
      }),
    });

  const [tree, setTree] = useState<DataNode[]>([]);

  useEffect(() => {
    setTree(() => {
      const pinned = threads.filter((t) => t.group === 'PINNED');
      const scheduled = threads.filter((t) => t.group === 'SCHEDULED');
      const others = threads.filter((t) => !t.group || t.group === 'DEFAULT');
      const archived = threads.filter((t) => t.group === 'ARCHIVED');

      const pinnedNodes = makeGroupNode('Pinned', 'threads_pinned', pinned);
      const scheduledNodes = makeGroupNode(
        'Scheduled',
        'threads_scheduled',
        scheduled,
      );
      const othersNodes = makeGroupNode('Others', 'threads_default', others);
      const archivedNodes = makeGroupNode(
        'Archived',
        'threads_archived',
        archived,
        { showEmpty: false },
      );

      const rootNodes = createTreeGroupNode({
        groupName: 'Threads',
        groupKey: 'threads',
        actions: [
          {
            key: 'new-thread',
            render: () => (
              <GroupActionButton
                size="small"
                icon={<PlusOutlined />}
                onClick={() => router.push(Path.Home)}
              >
                New
              </GroupActionButton>
            ),
          },
        ],
      })({
        quotaUsage: threads.length,
        // The groups below hold the threads; only say "No threads" when
        // there really are none.
        showEmpty: threads.length === 0,
      });

      return [
        ...rootNodes,
        ...pinnedNodes,
        ...scheduledNodes,
        ...othersNodes,
        ...archivedNodes,
      ];
    });
  }, [params?.id, threads]);

  return (
    <StyledSidebarTree
      treeData={tree}
      selectedKeys={selectedKeys}
      onSelect={onSelect}
      expandedKeys={props.expandedKeys}
      onExpand={(keys) => props.onExpand?.(keys as React.Key[])}
    />
  );
}
