import { ReactNode, useEffect } from 'react';
import { useRouter } from 'next/router';
import { Spin } from 'antd';
import { useAuth } from '@/contexts/AuthContext';
import { isSelfSignupAllowed } from '@/utils/auth';

const PUBLIC_PATHS = ['/login', '/signup'];

export default function RouteGuard({ children }: { children: ReactNode }) {
  const { user, loading, authRequired } = useAuth();
  const router = useRouter();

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
  if (authRequired && (loading || (!user && !isPublic))) {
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
