import { memo } from 'react';
import { Typography, Button } from 'antd';
import styled from 'styled-components';
import { getColumnTypeIcon } from '@/utils/columnType';

const { Text } = Typography;

export const StyledCell = styled.div`
  position: relative;

  .copy-icon {
    position: absolute;
    top: 50%;
    right: 0;
    transform: translateY(-50%);
    opacity: 0;
    transition: opacity 0.3s;
  }

  .ant-typography-copy {
    margin: -4px;
  }

  &:hover .copy-icon {
    opacity: 1;
  }
`;

export const ColumnTitle = memo((props: { name: string; type: any }) => {
  const { name, type } = props;
  const columnTypeIcon = getColumnTypeIcon({ type }, { title: type });

  return (
    <>
      {columnTypeIcon}
      <Text title={name} className="ml-1">
        {name}
      </Text>
    </>
  );
});

export const ColumnContext = memo(
  (props: { text: string; copyable: boolean }) => {
    const { text, copyable } = props;
    return (
      <StyledCell className="text-truncate">
        <span title={text} className="text text-container">
          {text}
        </span>
        {copyable && (
          <Button size="small" className="copy-icon">
            <Text copyable={{ text, tooltips: false }} className="gray-8" />
          </Button>
        )}
      </StyledCell>
    );
  },
);
