import { useMemo } from 'react';
import styled from 'styled-components';
import { Button, Popconfirm, Tooltip, Typography } from 'antd';
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import FileTextOutlined from '@ant-design/icons/FileTextOutlined';
import type { CommonSavedFullReportFragment } from '@/apollo/client/graphql/savedFullReport.generated';

const { Text } = Typography;

const StyledSider = styled.div`
  width: 220px;
  min-width: 220px;
  border-right: 1px solid #f0f0f0;
  display: flex;
  flex-direction: column;
  overflow: hidden;

  .full-reports-sider-header {
    padding: 12px 16px;
    font-weight: 600;
    font-size: 13px;
    color: #595959;
    border-bottom: 1px solid #f0f0f0;
    flex-shrink: 0;
  }

  .full-reports-sider-list {
    flex: 1;
    overflow-y: auto;
    padding: 4px 0;
  }

  .full-reports-sider-item {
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

      .full-reports-sider-item-delete {
        display: flex;
      }
    }

    &.selected {
      background: #e6f7ff;
      color: #1890ff;
    }
  }

  .full-reports-sider-item-icon {
    flex-shrink: 0;
    color: #8c8c8c;
    font-size: 14px;
  }

  .full-reports-sider-item-text {
    flex: 1;
    overflow: hidden;
    min-width: 0;
  }

  .full-reports-sider-item-delete {
    display: none;
    color: #8c8c8c;

    &:hover {
      color: #ff4d4f;
    }
  }
`;

interface Props {
  reports: CommonSavedFullReportFragment[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  onDelete: (id: number) => void;
}

export default function FullReportListSider({
  reports,
  selectedId,
  onSelect,
  onDelete,
}: Props) {
  const sorted = useMemo(
    () => [...reports].sort((a, b) => b.id - a.id),
    [reports],
  );

  return (
    <StyledSider>
      <div className="full-reports-sider-header">Saved ({reports.length})</div>
      <div className="full-reports-sider-list">
        {sorted.map((report) => (
          <div
            key={report.id}
            className={`full-reports-sider-item${report.id === selectedId ? ' selected' : ''}`}
            onClick={() => onSelect(report.id)}
          >
            <FileTextOutlined className="full-reports-sider-item-icon" />
            <div className="full-reports-sider-item-text">
              <Tooltip title={report.name} placement="right">
                <Text
                  ellipsis
                  style={{
                    fontSize: 13,
                    color: report.id === selectedId ? '#1890ff' : undefined,
                  }}
                >
                  {report.name}
                </Text>
              </Tooltip>
            </div>
            <Popconfirm
              title="Delete this Full Report?"
              okText="Delete"
              okType="danger"
              onConfirm={(e) => {
                e?.stopPropagation();
                onDelete(report.id);
              }}
              onCancel={(e) => e?.stopPropagation()}
            >
              <Button
                className="full-reports-sider-item-delete"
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
