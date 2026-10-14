import { ReactNode, useEffect } from 'react';
import { useRouter } from 'next/router';
import { Spin } from 'antd';
import { useAuth } from '@/contexts/AuthContext';

const PUBLIC_PATHS = ['/login', '/signup'];

export default function RouteGuard({ children }: { children: ReactNode }) {
  const { user, loading, authRequired } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authRequired) return;
    if (loading) return;
    const isPublic = PUBLIC_PATHS.some((p) => router.pathname.startsWith(p));
    if (!user && !isPublic) {
      router.replace({ pathname: '/login', query: { from: router.asPath } });
    }
    if (user && isPublic) {
      router.replace('/');
    }
  }, [user, loading, authRequired, router]);

  if (authRequired && loading) {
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
