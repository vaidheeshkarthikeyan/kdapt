import { useState } from 'react';
import { useRouter } from 'next/router';
import { Dropdown, Tooltip, Typography } from 'antd';
import {
  AppstoreOutlined,
  CaretDownOutlined,
  CheckOutlined,
  PlusOutlined,
} from '@ant-design/icons';
import styled from 'styled-components';
import { useModelSet } from '@/contexts/ModelSetContext';
import CreateModelSetModal from '@/components/modals/CreateModelSetModal';

const Wrapper = styled.div<{ $collapsed: boolean }>`
  padding: ${(p) => (p.$collapsed ? '8px 0' : '8px 12px')};
  border-bottom: 1px solid var(--sidebar-border);
`;

const Trigger = styled.button<{ $collapsed: boolean }>`
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  /* KDAPT Option-A: dropdown trigger pops slightly against the tinted
     sidebar — uses the dedicated control-bg token (white in light mode,
     a deeper teal-gray in dark mode) so it reads as an interactive
     surface rather than blending into the sidebar wash. */
  background: var(--sidebar-control-bg);
  border: 1px solid var(--sidebar-control-border);
  border-radius: 8px;
  padding: ${(p) => (p.$collapsed ? '6px' : '8px 10px')};
  cursor: pointer;
  color: var(--sidebar-text);
  text-align: left;
  transition:
    background-color 120ms ease,
    border-color 120ms ease;

  &:hover {
    background: var(--sidebar-hover);
    border-color: var(--sidebar-selected-bg);
  }
  &:focus-visible {
    outline: 2px solid var(--sidebar-selected-bg);
    outline-offset: 2px;
  }
`;

const Stack = styled.span`
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
`;

const Label = styled.span`
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--sidebar-section-header);
`;

const Name = styled.span`
  font-size: 13px;
  font-weight: 600;
  color: var(--sidebar-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
`;

interface Props {
  collapsed?: boolean;
}

export default function ModelSetSwitcher({ collapsed = false }: Props) {
  const { modelSets, active, setActive } = useModelSet();
  const [createOpen, setCreateOpen] = useState(false);
  const router = useRouter();
  // "+ New Model" is only relevant on the Modeling page, where the user is
  // already in table/relationship-editing mode. Hide it elsewhere to avoid
  // accidentally creating a shell ModelSet from chat/dashboard contexts.
  const isModelingPage = router.pathname.startsWith('/modeling');

  const baseItems = modelSets.map((ms) => ({
    key: String(ms.id),
    label: (
      <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        {active?.id === ms.id ? (
          <CheckOutlined style={{ color: 'var(--geekblue-6)' }} />
        ) : (
          <span style={{ width: 14 }} />
        )}
        <span style={{ flex: 1 }}>
          {ms.displayName}
          {ms.dataSource ? (
            <Typography.Text
              type="secondary"
              style={{ marginLeft: 6, fontSize: 11 }}
            >
              · {ms.dataSource.displayName}
            </Typography.Text>
          ) : null}
        </span>
      </span>
    ),
    onClick: () => {
      if (active?.id !== ms.id) setActive(ms.id);
    },
  }));

  const items = isModelingPage
    ? [
        ...baseItems,
        { type: 'divider' as const },
        {
          key: '__create__',
          label: (
            <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <PlusOutlined />
              New Model…
            </span>
          ),
          onClick: () => setCreateOpen(true),
        },
      ]
    : baseItems;

  const triggerLabel = active?.displayName || 'Select a Model';
  const dataSourceName = active?.dataSource?.displayName ?? '—';

  return (
    <Wrapper $collapsed={collapsed}>
      <Dropdown menu={{ items }} trigger={['click']} placement="bottomLeft">
        {collapsed ? (
          <Tooltip
            placement="right"
            title={`${dataSourceName} - ${triggerLabel}`}
          >
            <Trigger $collapsed type="button" aria-label="Switch Model">
              <AppstoreOutlined />
            </Trigger>
          </Tooltip>
        ) : (
          <Trigger
            $collapsed={false}
            type="button"
            aria-label="Switch Model"
          >
            <AppstoreOutlined style={{ color: 'var(--sidebar-section-header)' }} />
            <Stack>
              <Label>Model</Label>
              <Name title={`${dataSourceName} - ${triggerLabel}`}>
                {triggerLabel}
              </Name>
            </Stack>
            <CaretDownOutlined
              style={{ color: 'var(--sidebar-section-header)' }}
            />
          </Trigger>
        )}
      </Dropdown>

      <CreateModelSetModal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
      />
    </Wrapper>
  );
}
