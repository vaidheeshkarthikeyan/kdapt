import styled from 'styled-components';
import { Tooltip } from 'antd';
import TableOutlined from '@ant-design/icons/TableOutlined';
import EyeOutlined from '@ant-design/icons/EyeOutlined';
import SidebarTree, { sidebarCommonStyle } from './SidebarTree';
import ModelTree from './modeling/ModelTree';
import { Diagram } from '@/utils/data';
import ViewTree from './modeling/ViewTree';

export const StyledSidebarTree = styled(SidebarTree)`
  ${sidebarCommonStyle}

  .adm-treeNode {
    .ant-tree-title {
      display: inline-flex;
      flex-wrap: nowrap;
      min-width: 1px;
      flex-grow: 0;
    }
  }
`;

const RailNav = styled.nav`
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 0;
  gap: 4px;
`;

const RailItem = styled.div`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 8px;
  color: var(--gray-8);
  font-size: 18px;
  cursor: default;
  background: transparent;
`;

export interface Props {
  data: Diagram;
  onOpenModelDrawer: () => void;
  onSelect: (selectKeys) => void;
  collapsed?: boolean;
}

export default function Modeling(props: Props) {
  const { data, onSelect, onOpenModelDrawer, collapsed = false } = props;
  const { models = [], views = [] } = data || {};

  if (collapsed) {
    return (
      <RailNav>
        <Tooltip title={`Models (${models.length})`} placement="right">
          <RailItem aria-label="Models">
            <TableOutlined />
          </RailItem>
        </Tooltip>
        <Tooltip title={`Views (${views.length})`} placement="right">
          <RailItem aria-label="Views">
            <EyeOutlined />
          </RailItem>
        </Tooltip>
      </RailNav>
    );
  }

  return (
    <>
      <ModelTree
        models={models}
        onSelect={onSelect}
        selectedKeys={[]}
        onOpenModelDrawer={onOpenModelDrawer}
      />
      <ViewTree views={views} onSelect={onSelect} selectedKeys={[]} />
    </>
  );
}
