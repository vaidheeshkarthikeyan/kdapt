import styled from 'styled-components';
import { Typography } from 'antd';

const { Title, Text } = Typography;

const Wrapper = styled.div`
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 56px;
  padding: 10px 24px;
  background: var(--gray-1);
  border-bottom: 1px solid var(--gray-4);
`;

const TitleGroup = styled.div`
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
`;

const StyledTitle = styled(Title)`
  &.ant-typography {
    margin: 0 !important;
    font-size: 18px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--gray-10);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
`;

const SubtitleText = styled(Text)`
  &.ant-typography {
    color: var(--gray-7);
    font-size: 13px;
    line-height: 1.4;
  }
`;

const Actions = styled.div`
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
`;

interface Props {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
}

export default function PageHeader({ title, subtitle, actions }: Props) {
  return (
    <Wrapper>
      <TitleGroup>
        <StyledTitle level={4}>{title}</StyledTitle>
        {subtitle && <SubtitleText>{subtitle}</SubtitleText>}
      </TitleGroup>
      {actions && <Actions>{actions}</Actions>}
    </Wrapper>
  );
}
