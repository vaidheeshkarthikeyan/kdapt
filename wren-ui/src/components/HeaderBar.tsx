import { useLayoutEffect, useRef, useState } from 'react';
import { useRouter } from 'next/router';
import { Layout, Space } from 'antd';
import styled from 'styled-components';
import DatabaseOutlined from '@ant-design/icons/DatabaseOutlined';
import LogoBar from '@/components/LogoBar';
import { Path } from '@/utils/enum';
import Deploy from '@/components/deploy/Deploy';
import UserMenu from '@/components/auth/UserMenu';
import { AccessPermission, useAccess } from '@/contexts/ModelSetContext';
import { useGetSettingsQuery } from '@/apollo/client/graphql/settings.generated';

const { Header } = Layout;

const StyledHeader = styled(Header)`
  height: 56px;
  line-height: 56px;
  padding: 0 20px;
  background: var(--header-gradient);
  box-shadow:
    inset 0 -1px 0 rgba(255, 255, 255, 0.08),
    0 2px 8px rgba(0, 0, 0, 0.08);
  transition: background 300ms ease-out;
`;

const NavWrapper = styled.nav`
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 0;
  height: 56px;
  padding: 0 4px;
`;

const NavLink = styled.button<{ $active: boolean }>`
  position: relative;
  background: transparent;
  border: none;
  cursor: pointer;
  height: 56px;
  padding: 0 16px;
  color: rgba(255, 255, 255, ${(p) => (p.$active ? 1 : 0.72)});
  font-weight: ${(p) => (p.$active ? 600 : 500)};
  font-size: 14px;
  letter-spacing: 0.2px;
  transition: color 180ms cubic-bezier(0.4, 0, 0.2, 1);
  line-height: 1;

  &:hover,
  &:focus-visible {
    color: #ffffff;
    outline: none;
  }
`;

const InkBar = styled.span`
  position: absolute;
  bottom: 0;
  height: 2px;
  background: #ffffff;
  border-radius: 2px 2px 0 0;
  transition:
    left 250ms cubic-bezier(0.4, 0, 0.2, 1),
    width 250ms cubic-bezier(0.4, 0, 0.2, 1);
  pointer-events: none;
`;

const DataSourceChip = styled.span`
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 280px;
  padding: 4px 10px;
  background: rgba(255, 255, 255, 0.1);
  color: #ffffff;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.4;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  overflow: hidden;

  .ds-label {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
`;

type NavItem = {
  key: string;
  label: string;
  match: string;
  href: string;
  // Shown only to users holding this permission on the active ModelSet.
  permission?: AccessPermission;
};

const NAV_ITEMS: NavItem[] = [
  { key: 'home', label: 'Home', match: Path.Home, href: Path.Home },
  {
    key: 'modeling',
    label: 'Modeling',
    match: Path.Modeling,
    href: Path.Modeling,
    permission: 'model',
  },
  {
    key: 'knowledge',
    label: 'Knowledge',
    match: Path.Knowledge,
    href: Path.KnowledgeQuestionSQLPairs,
    permission: 'model',
  },
];

export default function HeaderBar() {
  const router = useRouter();
  const { pathname } = router;
  const showNav = !pathname.startsWith(Path.Onboarding);
  const isModeling = pathname.startsWith(Path.Modeling);
  const { can } = useAccess();
  const navItems = NAV_ITEMS.filter(
    (item) => !item.permission || can(item.permission),
  );
  const { data } = useGetSettingsQuery();
  const displayName = (data?.settings?.dataSource?.properties as any)
    ?.displayName as string | undefined;

  const navRef = useRef<HTMLElement>(null);
  const linkRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [inkStyle, setInkStyle] = useState<{ left: number; width: number }>({
    left: 0,
    width: 0,
  });

  const activeKey =
    navItems.find((item) => pathname.startsWith(item.match))?.key ?? null;

  useLayoutEffect(() => {
    if (!showNav || !activeKey || !navRef.current) {
      setInkStyle({ left: 0, width: 0 });
      return;
    }
    const target = linkRefs.current[activeKey];
    if (!target) return;

    const navRect = navRef.current.getBoundingClientRect();
    const linkRect = target.getBoundingClientRect();
    // center a 24px bar under the label
    const barWidth = Math.min(24, linkRect.width - 24);
    const left = linkRect.left - navRect.left + (linkRect.width - barWidth) / 2;
    setInkStyle({ left, width: barWidth });
  }, [activeKey, showNav, pathname]);

  return (
    <StyledHeader>
      <div className="d-flex justify-space-between align-center">
        <Space size={[32, 0]}>
          <LogoBar />
          {showNav && (
            <NavWrapper ref={navRef}>
              {navItems.map((item) => (
                <NavLink
                  key={item.key}
                  ref={(el) => {
                    linkRefs.current[item.key] = el;
                  }}
                  $active={activeKey === item.key}
                  onClick={() => router.push(item.href)}
                >
                  {item.label}
                </NavLink>
              ))}
              <InkBar style={inkStyle} />
            </NavWrapper>
          )}
        </Space>
        <Space size={[16, 0]}>
          {isModeling && can('model') && <Deploy />}
          {!!displayName && (
            <DataSourceChip title={displayName}>
              <DatabaseOutlined />
              <span className="ds-label">{displayName}</span>
            </DataSourceChip>
          )}
          <UserMenu />
        </Space>
      </div>
    </StyledHeader>
  );
}
