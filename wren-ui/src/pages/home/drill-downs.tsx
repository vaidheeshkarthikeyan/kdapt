import { useRouter } from 'next/router';
import { useEffect } from 'react';
import { Path } from '@/utils/enum';
import SiderLayout from '@/components/layouts/SiderLayout';
import useHomeSidebar from '@/hooks/useHomeSidebar';
import DrillDownsPage from '@/components/pages/home/drillDowns/DrillDownsPage';

export default function DrillDowns() {
  const router = useRouter();
  const homeSidebar = useHomeSidebar();
  const initialId = router.query.id ? Number(router.query.id) : null;

  useEffect(() => {
    if (process.env.NEXT_PUBLIC_DRILL_DOWNS_PAGE_ENABLED !== 'true') {
      router.replace(Path.Home);
    }
  }, [router]);

  if (process.env.NEXT_PUBLIC_DRILL_DOWNS_PAGE_ENABLED !== 'true') {
    return null;
  }

  return (
    <SiderLayout loading={false} color="gray-3" sidebar={homeSidebar}>
      <DrillDownsPage initialSelectedId={initialId} />
    </SiderLayout>
  );
}
