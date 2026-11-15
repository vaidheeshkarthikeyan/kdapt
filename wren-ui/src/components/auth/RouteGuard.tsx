import { ReactNode, useEffect } from 'react';
import { useRouter } from 'next/router';
import { Spin } from 'antd';
import { useAuth } from '@/contexts/AuthContext';
import { AccessPermission, useAccess } from '@/contexts/ModelSetContext';
import { isSelfSignupAllowed } from '@/utils/auth';

const PUBLIC_PATHS = ['/login', '/signup'];

// Pages that need more than 'view' on the active ModelSet. Users without the
// permission are sent to Home (the server rejects the calls regardless).
const PAGE_PERMISSIONS: { prefix: string; permission: AccessPermission }[] = [
  { prefix: '/modeling', permission: 'model' },
  { prefix: '/knowledge', permission: 'model' },
  { prefix: '/api-management', permission: 'model' },
];

export default function RouteGuard({ children }: { children: ReactNode }) {
  const { user, loading, authRequired } = useAuth();
  const { can, accessLoaded } = useAccess();
  const router = useRouter();
  const pageRule = PAGE_PERMISSIONS.find((r) =>
    router.pathname.startsWith(r.prefix),
  );
  const pageDenied =
    authRequired &&
    !!user &&
    !!pageRule &&
    accessLoaded &&
    !can(pageRule.permission);

  useEffect(() => {
    if (pageDenied) router.replace('/home');
  }, [pageDenied, router]);

  useEffect(() => {
    if (!authRequired) return;
    if (loading) return;
    const isPublic = PUBLIC_PATHS.some((p) => router.pathname.startsWith(p));
    if (router.pathname.startsWith('/signup') && !isSelfSignupAllowed()) {
      router.replace('/login');
      return;
    }
    if (!user && !isPublic) {
      router.replace({ pathname: '/login', query: { from: router.asPath } });
    }
    if (user && isPublic) {
      // Only follow same-site paths ("/x", not "//host") to avoid open redirects.
      const from = router.query.from;
      const target =
        typeof from === 'string' && /^\/(?!\/)/.test(from) ? from : '/';
      router.replace(target);
    }
  }, [user, loading, authRequired, router]);

  const isPublic = PUBLIC_PATHS.some((p) => router.pathname.startsWith(p));
  // Don't mount protected pages (and fire their queries) until signed in.
  const waitingForAccess =
    authRequired && !!user && !!pageRule && !accessLoaded;
  if (
    authRequired &&
    (loading || (!user && !isPublic) || waitingForAccess || pageDenied)
  ) {
    return (
      <div
        style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          minHeight: '100vh',
        }}
      >
        <Spin size="large" />
      </div>
    );
  }

  return <>{children}</>;
}
