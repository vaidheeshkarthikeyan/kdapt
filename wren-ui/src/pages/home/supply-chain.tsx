import { useRouter } from 'next/router';
import { useEffect } from 'react';
import { Path } from '@/utils/enum';
import SiderLayout from '@/components/layouts/SiderLayout';
import useHomeSidebar from '@/hooks/useHomeSidebar';
import { ConfigProvider } from 'antd';
import SupplyChainPage from '@/components/pages/home/supplyChain/SupplyChainPage';
import {
  LIGHT_PAGE_THEME,
  PALETTE,
} from '@/components/pages/home/supplyChain/theme';

export default function SupplyChain() {
  const router = useRouter();
  const homeSidebar = useHomeSidebar();

  useEffect(() => {
    if (process.env.NEXT_PUBLIC_SUPPLY_CHAIN_ENABLED !== 'true') {
      router.replace(Path.Home);
    }
  }, [router]);

  if (process.env.NEXT_PUBLIC_SUPPLY_CHAIN_ENABLED !== 'true') {
    return null;
  }

  return (
    <SiderLayout loading={false} color="gray-3" sidebar={homeSidebar}>
      {/* Pinned light: the app's dark theme is incomplete (see theme.ts). */}
      <ConfigProvider theme={LIGHT_PAGE_THEME}>
        <div
          style={{
            background: PALETTE.ink.surface,
            color: PALETTE.ink.primary,
            minHeight: '100%',
          }}
        >
          <SupplyChainPage />
        </div>
      </ConfigProvider>
    </SiderLayout>
  );
}
