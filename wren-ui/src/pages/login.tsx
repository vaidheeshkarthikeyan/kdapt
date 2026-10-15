import { useState } from 'react';
import { useRouter } from 'next/router';
import { Alert, Button, Card, Form, Input, Typography } from 'antd';
import { useAuth } from '@/contexts/AuthContext';
import { isSelfSignupAllowed } from '@/utils/auth';

const { Title, Text, Link } = Typography;

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onFinish = async (values: { email: string; password: string }) => {
    setError(null);
    setSubmitting(true);
    try {
      await login(values.email, values.password);
      const from = router.query.from;
      router.replace(
        typeof from === 'string' && /^\/(?!\/)/.test(from) ? from : '/',
      );
    } catch (err: any) {
      setError(err?.message || 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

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

        <Form layout="vertical" onFinish={onFinish} autoComplete="on">
          <Form.Item
            label="Email"
            name="email"
            rules={[{ required: true, type: 'email' }]}
          >
            <Input size="large" autoFocus autoComplete="username" />
          </Form.Item>
          <Form.Item
            label="Password"
            name="password"
            rules={[{ required: true, min: 8 }]}
          >
            <Input.Password size="large" autoComplete="current-password" />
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

        <div style={{ textAlign: 'center', marginTop: 16 }}>
          <Text type="secondary">
            {isSelfSignupAllowed() ? (
              <>
                New here? <Link href="/signup">Create an account</Link>
              </>
            ) : (
              'Need an account? Ask your KDAPT administrator.'
            )}
          </Text>
        </div>
      </Card>
    </div>
  );
}
