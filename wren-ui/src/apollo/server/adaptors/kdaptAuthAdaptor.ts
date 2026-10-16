import axios, { AxiosInstance } from 'axios';
import { getLogger } from '@server/utils';

const logger = getLogger('KdaptAuthAdaptor');

export interface KdaptAuthUser {
  id: string;
  email: string;
  full_name?: string | null;
  is_admin: boolean;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface KdaptAuthLoginResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: KdaptAuthUser;
}

export interface KdaptAuthVerifyResponse {
  valid: boolean;
  user: KdaptAuthUser | null;
  reason: string | null;
}

export interface KdaptAuthProvider {
  id: string;
  name: string;
}

export interface IKdaptAuthAdaptor {
  providers(): Promise<KdaptAuthProvider[]>;
  ssoAuthorize(
    provider: string,
    redirectUri: string,
  ): Promise<{ authorizationUrl: string; flowToken: string }>;
  ssoCallback(input: {
    flowToken: string;
    code: string;
    state: string;
    redirectUri: string;
  }): Promise<KdaptAuthLoginResponse>;
  signup(input: {
    email: string;
    password: string;
    fullName?: string;
  }): Promise<KdaptAuthUser>;
  login(input: {
    email: string;
    password: string;
  }): Promise<KdaptAuthLoginResponse>;
  logout(token: string): Promise<void>;
  changePassword(
    token: string,
    input: { currentPassword: string; newPassword: string },
  ): Promise<void>;
  verify(token: string): Promise<KdaptAuthVerifyResponse>;
  me(token: string): Promise<KdaptAuthUser>;
  listUsers(adminToken: string): Promise<KdaptAuthUser[]>;
  createUser(
    adminToken: string,
    input: {
      email: string;
      password: string;
      fullName?: string;
      isAdmin?: boolean;
    },
  ): Promise<KdaptAuthUser>;
  updateUser(
    adminToken: string,
    userId: string,
    input: {
      fullName?: string;
      isAdmin?: boolean;
      status?: string;
      password?: string;
    },
  ): Promise<KdaptAuthUser>;
  deleteUser(adminToken: string, userId: string): Promise<void>;
}

export class KdaptAuthAdaptor implements IKdaptAuthAdaptor {
  private client: AxiosInstance;

  constructor({ baseUrl }: { baseUrl: string }) {
    this.client = axios.create({
      baseURL: baseUrl,
      timeout: 10_000,
    });
  }

  private bearer(token: string) {
    return { Authorization: `Bearer ${token}` };
  }

  public async providers(): Promise<KdaptAuthProvider[]> {
    const { data } = await this.client.get('/api/v1/auth/providers');
    return data.providers;
  }

  public async ssoAuthorize(
    provider: string,
    redirectUri: string,
  ): Promise<{ authorizationUrl: string; flowToken: string }> {
    const { data } = await this.client.post(
      `/api/v1/auth/sso/${encodeURIComponent(provider)}/authorize`,
      { redirect_uri: redirectUri },
    );
    return {
      authorizationUrl: data.authorization_url,
      flowToken: data.flow_token,
    };
  }

  public async ssoCallback(input: {
    flowToken: string;
    code: string;
    state: string;
    redirectUri: string;
  }): Promise<KdaptAuthLoginResponse> {
    const { data } = await this.client.post(
      '/api/v1/auth/sso/callback',
      {
        flow_token: input.flowToken,
        code: input.code,
        state: input.state,
        redirect_uri: input.redirectUri,
      },
      // Token exchange + JWKS fetch at the provider can take a few seconds.
      { timeout: 30_000 },
    );
    return data;
  }

  public async signup(input: {
    email: string;
    password: string;
    fullName?: string;
  }): Promise<KdaptAuthUser> {
    const { data } = await this.client.post('/api/v1/auth/signup', {
      email: input.email,
      password: input.password,
      full_name: input.fullName,
    });
    return data;
  }

  public async login(input: {
    email: string;
    password: string;
  }): Promise<KdaptAuthLoginResponse> {
    const { data } = await this.client.post('/api/v1/auth/login', input);
    return data;
  }

  public async logout(token: string): Promise<void> {
    await this.client.post('/api/v1/auth/logout', null, {
      headers: this.bearer(token),
    });
  }

  public async changePassword(
    token: string,
    input: { currentPassword: string; newPassword: string },
  ): Promise<void> {
    await this.client.post(
      '/api/v1/auth/change-password',
      {
        current_password: input.currentPassword,
        new_password: input.newPassword,
      },
      { headers: this.bearer(token) },
    );
  }

  public async verify(token: string): Promise<KdaptAuthVerifyResponse> {
    try {
      const { data } = await this.client.post('/api/v1/auth/verify', { token });
      return data;
    } catch (err: any) {
      logger.warn(`Auth verify failed: ${err.message}`);
      return { valid: false, user: null, reason: 'auth_service_unreachable' };
    }
  }

  public async me(token: string): Promise<KdaptAuthUser> {
    const { data } = await this.client.get('/api/v1/auth/me', {
      headers: this.bearer(token),
    });
    return data;
  }

  public async listUsers(adminToken: string): Promise<KdaptAuthUser[]> {
    const { data } = await this.client.get('/api/v1/users', {
      headers: this.bearer(adminToken),
    });
    return data;
  }

  public async createUser(
    adminToken: string,
    input: {
      email: string;
      password: string;
      fullName?: string;
      isAdmin?: boolean;
    },
  ): Promise<KdaptAuthUser> {
    const { data } = await this.client.post(
      '/api/v1/users',
      {
        email: input.email,
        password: input.password,
        full_name: input.fullName,
        is_admin: input.isAdmin ?? false,
      },
      { headers: this.bearer(adminToken) },
    );
    return data;
  }

  public async updateUser(
    adminToken: string,
    userId: string,
    input: {
      fullName?: string;
      isAdmin?: boolean;
      status?: string;
      password?: string;
    },
  ): Promise<KdaptAuthUser> {
    const payload: Record<string, unknown> = {};
    if (input.fullName !== undefined) payload.full_name = input.fullName;
    if (input.isAdmin !== undefined) payload.is_admin = input.isAdmin;
    if (input.status !== undefined) payload.status = input.status;
    if (input.password !== undefined) payload.password = input.password;
    const { data } = await this.client.patch(
      `/api/v1/users/${userId}`,
      payload,
      { headers: this.bearer(adminToken) },
    );
    return data;
  }

  public async deleteUser(adminToken: string, userId: string): Promise<void> {
    await this.client.delete(`/api/v1/users/${userId}`, {
      headers: this.bearer(adminToken),
    });
  }
}
