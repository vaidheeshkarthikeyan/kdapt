import { useMemo } from 'react';
import styled from 'styled-components';
import { Button, Popconfirm, Tooltip, Typography } from 'antd';
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import ApartmentOutlined from '@ant-design/icons/ApartmentOutlined';

// SavedDrillDown shape mirrors the GraphQL fragment in
// apollo/client/graphql/drillDown.ts (CommonSavedDrillDown). Once
// `yarn generate-gql` runs the typed fragment is available; until then
// this minimal shape keeps the component compiling.
export interface SavedDrillDownSummary {
  id: number;
  name: string;
  description?: string | null;
}

const { Text } = Typography;

const StyledSider = styled.div`
  width: 220px;
  min-width: 220px;
  border-right: 1px solid #f0f0f0;
  display: flex;
  flex-direction: column;
  overflow: hidden;

  .drill-downs-sider-header {
    padding: 12px 16px;
    font-weight: 600;
    font-size: 13px;
    color: #595959;
    border-bottom: 1px solid #f0f0f0;
    flex-shrink: 0;
  }

  .drill-downs-sider-list {
    flex: 1;
    overflow-y: auto;
    padding: 4px 0;
  }

  .drill-downs-sider-item {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 8px 12px;
    cursor: pointer;
    border-radius: 0;
    transition: background 0.15s;
    position: relative;

    &:hover {
      background: #f5f5f5;

      .drill-downs-sider-item-delete {
        display: flex;
      }
    }

    &.selected {
      background: #e6f7ff;
      color: #1890ff;
    }
  }

  .drill-downs-sider-item-icon {
    flex-shrink: 0;
    color: #8c8c8c;
    font-size: 14px;
  }

  .drill-downs-sider-item-text {
    flex: 1;
    overflow: hidden;
    min-width: 0;
  }

  .drill-downs-sider-item-delete {
    display: none;
    color: #8c8c8c;

    &:hover {
      color: #ff4d4f;
    }
  }
`;

interface Props {
  drillDowns: SavedDrillDownSummary[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  onDelete: (id: number) => void;
}

export default function DrillDownListSider({
  drillDowns,
  selectedId,
  onSelect,
  onDelete,
}: Props) {
  const sorted = useMemo(
    () => [...drillDowns].sort((a, b) => b.id - a.id),
    [drillDowns],
  );

  return (
    <StyledSider>
      <div className="drill-downs-sider-header">
        Saved ({drillDowns.length})
      </div>
      <div className="drill-downs-sider-list">
        {sorted.map((d) => (
          <div
            key={d.id}
            className={`drill-downs-sider-item${d.id === selectedId ? ' selected' : ''}`}
            onClick={() => onSelect(d.id)}
          >
            <ApartmentOutlined className="drill-downs-sider-item-icon" />
            <div className="drill-downs-sider-item-text">
              <Tooltip title={d.name} placement="right">
                <Text
                  ellipsis
                  style={{
                    fontSize: 13,
                    color: d.id === selectedId ? '#1890ff' : undefined,
                  }}
                >
                  {d.name}
                </Text>
              </Tooltip>
            </div>
            <Popconfirm
              title="Delete this Drill Down?"
              okText="Delete"
              okType="danger"
              onConfirm={(e) => {
                e?.stopPropagation();
                onDelete(d.id);
              }}
              onCancel={(e) => e?.stopPropagation()}
            >
              <Button
                className="drill-downs-sider-item-delete"
                type="text"
                size="small"
                icon={<DeleteOutlined />}
                onClick={(e) => e.stopPropagation()}
              />
            </Popconfirm>
          </div>
        ))}
      </div>
    </StyledSider>
  );
}
