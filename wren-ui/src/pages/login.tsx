import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import {
  Alert,
  Button,
  Card,
  Divider,
  Form,
  Input,
  Space,
  Spin,
  Typography,
} from 'antd';
import GoogleOutlined from '@ant-design/icons/GoogleOutlined';
import WindowsOutlined from '@ant-design/icons/WindowsOutlined';
import { useAuth } from '@/contexts/AuthContext';
import { isSelfSignupAllowed } from '@/utils/auth';

const { Title, Text, Link } = Typography;

const SSO_ICONS: Record<string, JSX.Element> = {
  microsoft: <WindowsOutlined />,
  google: <GoogleOutlined />,
};

// Only same-site paths ("/x", not "//host") to avoid open redirects.
const safeFrom = (value: unknown): string =>
  typeof value === 'string' && /^\/(?!\/)/.test(value) ? value : '/';

// The SSO callback redirects to /login#sso=<base64url JSON>.
const readSsoFragment = (): {
  accessToken: string;
  expiresAt: string;
  from: string;
} | null => {
  const match = window.location.hash.match(/^#sso=([A-Za-z0-9_-]+)$/);
  if (!match) return null;
  try {
    const base64 = match[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(window.atob(base64));
  } catch {
    return null;
  }
};

export default function LoginPage() {
  const router = useRouter();
  const { login, completeSso, providers } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [completingSso, setCompletingSso] = useState(false);

  const from = safeFrom(router.query.from);
  const localEnabled = providers?.some((p) => p.id === 'local');
  const ssoProviders = (providers ?? []).filter((p) => p.id !== 'local');

  useEffect(() => {
    if (!router.isReady) return;
    const ssoError = router.query.sso_error;
    if (typeof ssoError === 'string') setError(ssoError);

    const sso = readSsoFragment();
    if (!sso) return;
    setCompletingSso(true);
    const target = safeFrom(sso.from);
    // Drop the token from the URL first; keep `from` for the route guard.
    router
      .replace({ pathname: '/login', query: { from: target } }, undefined, {
        shallow: true,
      })
      .then(() => completeSso(sso.accessToken, sso.expiresAt))
      .then(() => router.replace(target))
      .catch((err: any) => {
        setError(err?.message || 'Single sign-on failed');
        setCompletingSso(false);
      });
    // Run once when the router is ready.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router.isReady]);

  const onFinish = async (values: { email: string; password: string }) => {
    setError(null);
    setSubmitting(true);
    try {
      await login(values.email, values.password);
      router.replace(from);
    } catch (err: any) {
      setError(err?.message || 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  const loadingOptions = providers === null || completingSso;

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'var(--gray-2)',
      }}
    >
      <Card style={{ width: 400 }}>
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <img src="/KDAPT.ico" alt="KDAPT" width={48} height={48} />
          <Title level={3} style={{ marginTop: 12, marginBottom: 0 }}>
            Sign in to KDAPT
          </Title>
        </div>

        {error && (
          <Alert
            type="error"
            message={error}
            showIcon
            style={{ marginBottom: 16 }}
          />
        )}

        {loadingOptions ? (
          <div style={{ textAlign: 'center', padding: 24 }}>
            <Spin />
          </div>
        ) : (
          <>
            {ssoProviders.length > 0 && (
              <Space direction="vertical" style={{ width: '100%' }}>
                {ssoProviders.map((p) => (
                  <Button
                    key={p.id}
                    block
                    size="large"
                    icon={SSO_ICONS[p.id]}
                    href={`/api/auth/sso/${p.id}?from=${encodeURIComponent(from)}`}
                  >
                    Sign in with {p.name}
                  </Button>
                ))}
              </Space>
            )}

            {ssoProviders.length > 0 && localEnabled && (
              <Divider plain>
                <Text type="secondary">or</Text>
              </Divider>
            )}

            {localEnabled && (
              <Form layout="vertical" onFinish={onFinish} autoComplete="on">
                <Form.Item
                  label="Email"
                  name="email"
                  rules={[{ required: true, type: 'email' }]}
                >
                  <Input
                    size="large"
                    autoFocus={ssoProviders.length === 0}
                    autoComplete="username"
                  />
                </Form.Item>
                <Form.Item
                  label="Password"
                  name="password"
                  rules={[{ required: true, min: 8 }]}
                >
                  <Input.Password
                    size="large"
                    autoComplete="current-password"
                  />
                </Form.Item>
                <Button
                  type="primary"
                  htmlType="submit"
                  block
                  size="large"
                  loading={submitting}
                >
                  Sign in
                </Button>
              </Form>
            )}

            {!localEnabled && ssoProviders.length === 0 && (
              <Alert
                type="warning"
                showIcon
                message="No sign-in method is configured. Check AUTH_PROVIDERS."
              />
            )}
          </>
        )}

        <div style={{ textAlign: 'center', marginTop: 16 }}>
          <Text type="secondary">
            {isSelfSignupAllowed() && localEnabled ? (
              <>
                New here? <Link href="/signup">Create an account</Link>
              </>
            ) : (
              'Need access? Ask your KDAPT administrator.'
            )}
          </Text>
        </div>
      </Card>
    </div>
  );
}
