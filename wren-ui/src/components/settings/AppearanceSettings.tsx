import styled from 'styled-components';
import { Radio, Typography, Space } from 'antd';
import CheckOutlined from '@ant-design/icons/CheckOutlined';
import { useAppTheme } from '@/contexts/AppTheme';
import {
  THEME_PRESETS,
  ThemeMode,
  ThemePresetId,
} from '@/constants/themePresets';

const { Title, Text } = Typography;

const Wrapper = styled.div`
  padding: 24px 32px;
  display: flex;
  flex-direction: column;
  gap: 28px;
`;

const SectionTitle = styled(Title)`
  &.ant-typography {
    margin: 0 !important;
    font-size: 15px;
    font-weight: 600;
    color: var(--gray-10);
  }
`;

const SectionSubtitle = styled(Text)`
  &.ant-typography {
    color: var(--gray-7);
    font-size: 13px;
  }
`;

const PresetGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  max-width: 520px;
`;

const PresetCard = styled.button<{ $active: boolean }>`
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-radius: 10px;
  border: 2px solid
    ${(p) => (p.$active ? 'var(--geekblue-6)' : 'var(--gray-4)')};
  background: var(--gray-1);
  cursor: pointer;
  text-align: left;
  transition:
    border-color 150ms ease-out,
    box-shadow 150ms ease-out,
    transform 100ms ease-out;

  &:hover {
    border-color: ${(p) => (p.$active ? 'var(--geekblue-6)' : 'var(--gray-6)')};
    box-shadow: var(--shadow-elev-2);
  }

  &:active {
    transform: scale(0.99);
  }

  &:focus-visible {
    outline: 2px solid var(--geekblue-5);
    outline-offset: 2px;
  }
`;

const PresetSwatch = styled.div<{ $gradient: string }>`
  height: 36px;
  border-radius: 6px;
  background: ${(p) => p.$gradient};
  box-shadow: var(--shadow-elev-1);
`;

const PresetLabel = styled.div`
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
`;

const PresetName = styled.span`
  font-size: 13px;
  font-weight: 600;
  color: var(--gray-10);
`;

const PresetDescription = styled.span`
  font-size: 12px;
  color: var(--gray-7);
  line-height: 1.4;
`;

const CheckBadge = styled.span`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--geekblue-6);
  color: #fff;
  font-size: 11px;
  flex-shrink: 0;
`;

export default function AppearanceSettings() {
  const { preset, mode, setPreset, setMode } = useAppTheme();

  return (
    <Wrapper>
      <div>
        <SectionTitle level={5}>Color mode</SectionTitle>
        <div style={{ marginTop: 4, marginBottom: 12 }}>
          <SectionSubtitle>
            Choose between light, dark, or letting your operating system decide.
          </SectionSubtitle>
        </div>
        <Radio.Group
          value={mode}
          onChange={(e) => setMode(e.target.value as ThemeMode)}
        >
          <Space direction="horizontal" size={8}>
            <Radio.Button value="light">Light</Radio.Button>
            <Radio.Button value="dark">Dark</Radio.Button>
            <Radio.Button value="system">System</Radio.Button>
          </Space>
        </Radio.Group>
      </div>

      <div>
        <SectionTitle level={5}>Theme preset</SectionTitle>
        <div style={{ marginTop: 4, marginBottom: 12 }}>
          <SectionSubtitle>
            Swap the top bar gradient. The rest of the interface stays
            consistent across presets.
          </SectionSubtitle>
        </div>
        <PresetGrid>
          {THEME_PRESETS.map((p) => {
            const active = p.id === preset.id;
            return (
              <PresetCard
                key={p.id}
                $active={active}
                onClick={() => setPreset(p.id as ThemePresetId)}
                aria-pressed={active}
                aria-label={`Use ${p.label} preset`}
              >
                <PresetSwatch $gradient={p.headerGradient} />
                <PresetLabel>
                  <div className="d-flex flex-column">
                    <PresetName>{p.label}</PresetName>
                    <PresetDescription>{p.description}</PresetDescription>
                  </div>
                  {active && (
                    <CheckBadge aria-hidden="true">
                      <CheckOutlined />
                    </CheckBadge>
                  )}
                </PresetLabel>
              </PresetCard>
            );
          })}
        </PresetGrid>
      </div>
    </Wrapper>
  );
}
