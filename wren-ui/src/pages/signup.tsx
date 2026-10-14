import { useState } from 'react';
import { useRouter } from 'next/router';
import { Alert, Button, Card, Form, Input, Typography } from 'antd';
import { useAuth } from '@/contexts/AuthContext';

const { Title, Text, Link } = Typography;

export default function SignupPage() {
  const router = useRouter();
  const { signup, login } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onFinish = async (values: {
    email: string;
    password: string;
    fullName?: string;
  }) => {
    setError(null);
    setSubmitting(true);
    try {
      await signup(values.email, values.password, values.fullName);
      // Auto-login after successful signup so the new user lands inside the app.
      await login(values.email, values.password);
      router.replace('/');
    } catch (err: any) {
      setError(err?.message || 'Sign up failed');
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
      <Card style={{ width: 420 }}>
        <div style={{ textAlign: 'center', marginBottom: 24 }}>
          <img src="/KDAPT.ico" alt="KDAPT" width={48} height={48} />
          <Title level={3} style={{ marginTop: 12, marginBottom: 0 }}>
            Create your KDAPT account
          </Title>
          <Text type="secondary">
            The first user becomes the admin automatically.
          </Text>
        </div>

        {error && (
          <Alert
            type="error"
            message={error}
            showIcon
            style={{ marginBottom: 16 }}
          />
        )}

        <Form layout="vertical" onFinish={onFinish}>
          <Form.Item label="Full name" name="fullName">
            <Input size="large" autoFocus />
          </Form.Item>
          <Form.Item
            label="Email"
            name="email"
            rules={[{ required: true, type: 'email' }]}
          >
            <Input size="large" autoComplete="email" />
          </Form.Item>
          <Form.Item
            label="Password"
            name="password"
            rules={[
              { required: true, min: 8, message: 'Minimum 8 characters' },
            ]}
          >
            <Input.Password size="large" autoComplete="new-password" />
          </Form.Item>
          <Button
            type="primary"
            htmlType="submit"
            block
            size="large"
            loading={submitting}
          >
            Create account
          </Button>
        </Form>

        <div style={{ textAlign: 'center', marginTop: 16 }}>
          <Text type="secondary">
            Already have an account? <Link href="/login">Sign in</Link>
          </Text>
        </div>
      </Card>
    </div>
  );
}
