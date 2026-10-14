import styled from 'styled-components';
import { Button } from 'antd';
import type { TreeDataNode as DataNode } from 'antd';
import InboxOutlined from '@ant-design/icons/InboxOutlined';
import { getColumnTypeIcon } from '@/utils/columnType';
import { PrimaryKeyIcon, RelationshipIcon } from '@/utils/icons';
import { ComposeDiagramField } from '@/utils/data';
import { assign, isEmpty, snakeCase, lowerCase } from 'lodash';
import GroupTreeTitle, { ActionType } from './modeling/GroupTreeTitle';
import { getJoinTypeText } from '@/utils/data';
import { NODE_TYPE } from '@/utils/enum';
import { getNodeTypeIcon } from '@/utils/nodeType';

type TreeNode = DataNode;

const ColumnNode = ({ title, relation, primary }) => {
  const append = (
    <>
      {relation && (
        <span
          className="adm-treeNode--relation"
          title={`${relation.name}: ${getJoinTypeText(relation.joinType)}`}
        >
          <RelationshipIcon />
        </span>
      )}
      {primary && (
        <span className="adm-treeNode--primary" title="Primary Key">
          <PrimaryKeyIcon />
        </span>
      )}
    </>
  );

  return (
    <>
      <span title={title}>{title}</span>
      {append}
    </>
  );
};

const getChildrenSubtitle = (nodeKey: string, title: string) => [
  {
    title,
    key: `${nodeKey}_${snakeCase(title)}`,
    className: 'adm-treeNode--subtitle adm-treeNode--selectNone',
    selectable: false,
    isLeaf: true,
  },
];

export const getColumnNode = (
  nodeKey: string,
  columns: ComposeDiagramField[],
  title?: string,
): TreeNode[] => {
  if (columns.length === 0) return [];

  return [
    ...(title ? getChildrenSubtitle(nodeKey, title) : []),
    ...columns.map((column): TreeNode => {
      // show the model icon for relation item
      const isRelation = column.nodeType === NODE_TYPE.RELATION;
      const icon = isRelation
        ? getNodeTypeIcon({ nodeType: NODE_TYPE.MODEL })
        : getColumnTypeIcon(column, { title: column.type });

      return {
        icon,
        className: 'adm-treeNode adm-treeNode-column adm-treeNode--selectNode',
        title: (
          <ColumnNode
            title={column.displayName}
            relation={isRelation ? column : null}
            primary={column?.isPrimaryKey}
          />
        ),
        key: column.id,
        selectable: false,
        isLeaf: true,
      };
    }),
  ];
};

interface GroupSet {
  groupName: string;
  groupKey: string;
  quotaUsage?: number;
  appendSlot?: React.ReactNode;
  children?: DataNode[];
  actions: ActionType[];
  showEmpty?: boolean;
  nestChildren?: boolean;
}

export const createTreeGroupNode =
  (sourceData: GroupSet) => (updatedData?: Partial<GroupSet>) => {
    const {
      groupName = '',
      groupKey = '',
      quotaUsage,
      actions,
      children = [],
      appendSlot,
    } = assign(sourceData, updatedData);

    const emptyChildren = [
      {
        title: (
          <span className="d-inline-flex align-center">
            <InboxOutlined
              style={{
                fontSize: 14,
                color: 'var(--gray-6)',
                marginRight: 6,
              }}
            />
            No {lowerCase(groupName)}
          </span>
        ),
        key: `${groupKey}-empty`,
        selectable: false,
        className: 'adm-treeNode adm-treeNode--empty adm-treeNode--selectNode',
      },
    ];
    const childrenData = isEmpty(children)
      ? sourceData.showEmpty ?? updatedData?.showEmpty ?? true
        ? emptyChildren
        : []
      : children;

    // If nestChildren is true, return a single expandable node with nested children
    if (sourceData.nestChildren || updatedData?.nestChildren) {
      const node: DataNode = {
        className: 'adm-treeNode--group',
        title: (
          <GroupTreeTitle
            title={groupName}
            quotaUsage={quotaUsage}
            appendSlot={appendSlot}
            actions={actions}
          />
        ),
        key: groupKey,
        selectable: false,
        isLeaf: false,
        children: childrenData,
      } as any;
      return [node];
    }

    // Default: return a header node followed by sibling children
    return [
      {
        className: 'adm-treeNode--group',
        title: (
          <GroupTreeTitle
            title={groupName}
            quotaUsage={quotaUsage}
            appendSlot={appendSlot}
            actions={actions}
          />
        ),
        key: groupKey,
        selectable: false,
        isLeaf: true,
      },
      ...childrenData,
    ];
  };

export const GroupActionButton = styled(Button)`
  font-size: 12px;
  height: auto;
  background: transparent;
  color: var(--gray-8);
  &:hover {
    background-color: transparent;
  }
  &:focus {
    border-color: var(--gray-5);
    background: transparent;
    color: var(--gray-8);
  }
`;
