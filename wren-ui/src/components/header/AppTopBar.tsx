import { Tag, Typography } from 'antd';
import styled from 'styled-components';
import { useAuth } from '@/contexts/AuthContext';
import { useModelSet } from '@/contexts/ModelSetContext';

const Bar = styled.div`
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 12px;
  padding: 6px 16px;
  border-bottom: 1px solid var(--gray-4);
  background: var(--gray-1);
  min-height: 36px;
`;

const Label = styled(Typography.Text)`
  font-size: 12px;
  color: var(--gray-7);
`;

const Pair = styled(Typography.Text)`
  font-size: 13px;
  font-weight: 600;
  color: var(--gray-10);
`;

export default function AppTopBar() {
  const { user } = useAuth();
  const { active } = useModelSet();

  const dataSourceName = active?.dataSource?.displayName ?? '—';
  const modelName = active?.displayName ?? '—';

  return (
    <Bar>
      <Label>Active:</Label>
      <Pair>
        {dataSourceName} · {modelName}
      </Pair>
      {user && (
        <>
          <Label style={{ marginLeft: 12 }}>{user.email}</Label>
          {user.isAdmin && <Tag color="gold">Admin</Tag>}
        </>
      )}
    </Bar>
  );
}
