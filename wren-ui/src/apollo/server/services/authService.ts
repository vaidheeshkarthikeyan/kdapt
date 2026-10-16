import { getLogger } from '@server/utils';
import * as Errors from '@server/utils/error';
import {
  KdaptAuthProvider,
  IKdaptAuthAdaptor,
  KdaptAuthLoginResponse,
} from '@server/adaptors/kdaptAuthAdaptor';
import { IUserRepository, User } from '@server/repositories/userRepository';

const logger = getLogger('AuthService');

export interface AuthLoginResult {
  accessToken: string;
  expiresAt: string;
  user: User;
}

export interface IAuthService {
  signup(input: {
    email: string;
    password: string;
    fullName?: string;
  }): Promise<User>;
  login(input: { email: string; password: string }): Promise<AuthLoginResult>;
  logout(token: string): Promise<void>;
  changePassword(
    token: string,
    input: { currentPassword: string; newPassword: string },
  ): Promise<void>;
  resolveUserFromToken(token: string): Promise<User | null>;
  listProviders(): Promise<KdaptAuthProvider[]>;
  ssoStart(
    provider: string,
    redirectUri: string,
  ): Promise<{ authorizationUrl: string; flowToken: string }>;
  ssoComplete(input: {
    flowToken: string;
    code: string;
    state: string;
    redirectUri: string;
  }): Promise<AuthLoginResult>;
}

// Every GraphQL/REST request resolves its token; caching the verification
// briefly avoids a Kdapt-Auth round trip + DB upsert per request. Logout
// evicts immediately; an admin disabling a user takes effect within the TTL.
const VERIFY_CACHE_TTL_MS = 60_000;

// Turn a Kdapt-Auth HTTP error into a GraphQL error with a readable message
// (e.g. "Invalid credentials", "Only karyatech.com email addresses are
// allowed") instead of "Request failed with status code 401".
export const toAuthError = (err: any, fallback: string) => {
  const status = err?.response?.status;
  const detail = err?.response?.data?.detail;
  let message: string;
  if (typeof detail === 'string') {
    message = detail;
  } else if (Array.isArray(detail)) {
    message = detail
      .map((d) => d?.msg)
      .filter(Boolean)
      .join('; ');
  } else {
    message = status ? fallback : 'Authentication service is unavailable';
  }
  let code = Errors.GeneralErrorCodes.INTERNAL_SERVER_ERROR;
  if (status === 401) code = Errors.GeneralErrorCodes.UNAUTHENTICATED;
  if (status === 403) code = Errors.GeneralErrorCodes.FORBIDDEN;
  return Errors.create(code, { customMessage: message || fallback });
};

export class AuthService implements IAuthService {
  private verifyCache = new Map<string, { user: User; expiresAt: number }>();

  constructor(
    private kdaptAuth: IKdaptAuthAdaptor,
    private userRepository: IUserRepository,
  ) {}

  public async signup(input: {
    email: string;
    password: string;
    fullName?: string;
  }): Promise<User> {
    let remote;
    try {
      remote = await this.kdaptAuth.signup(input);
    } catch (err: any) {
      throw toAuthError(err, 'Sign up failed');
    }
    return this.userRepository.upsertFromAuth({
      externalId: remote.id,
      email: remote.email,
      fullName: remote.full_name,
      isAdmin: remote.is_admin,
    });
  }

  public async login(input: {
    email: string;
    password: string;
  }): Promise<AuthLoginResult> {
    let remote: KdaptAuthLoginResponse;
    try {
      remote = await this.kdaptAuth.login(input);
    } catch (err: any) {
      throw toAuthError(err, 'Login failed');
    }
    const user = await this.userRepository.upsertFromAuth({
      externalId: remote.user.id,
      email: remote.user.email,
      fullName: remote.user.full_name,
      isAdmin: remote.user.is_admin,
    });
    return {
      accessToken: remote.access_token,
      expiresAt: remote.expires_at,
      user,
    };
  }

  public async listProviders(): Promise<KdaptAuthProvider[]> {
    try {
      return await this.kdaptAuth.providers();
    } catch (err: any) {
      throw toAuthError(err, 'Could not load sign-in options');
    }
  }

  public async ssoStart(
    provider: string,
    redirectUri: string,
  ): Promise<{ authorizationUrl: string; flowToken: string }> {
    try {
      return await this.kdaptAuth.ssoAuthorize(provider, redirectUri);
    } catch (err: any) {
      throw toAuthError(err, 'Could not start single sign-on');
    }
  }

  public async ssoComplete(input: {
    flowToken: string;
    code: string;
    state: string;
    redirectUri: string;
  }): Promise<AuthLoginResult> {
    let remote: KdaptAuthLoginResponse;
    try {
      remote = await this.kdaptAuth.ssoCallback(input);
    } catch (err: any) {
      throw toAuthError(err, 'Single sign-on failed');
    }
    const user = await this.userRepository.upsertFromAuth({
      externalId: remote.user.id,
      email: remote.user.email,
      fullName: remote.user.full_name,
      isAdmin: remote.user.is_admin,
    });
    return {
      accessToken: remote.access_token,
      expiresAt: remote.expires_at,
      user,
    };
  }

  public async logout(token: string): Promise<void> {
    this.verifyCache.delete(token);
    try {
      await this.kdaptAuth.logout(token);
    } catch (err: any) {
      logger.warn(`Logout failed at auth service: ${err.message}`);
    }
  }

  public async changePassword(
    token: string,
    input: { currentPassword: string; newPassword: string },
  ): Promise<void> {
    try {
      await this.kdaptAuth.changePassword(token, input);
    } catch (err: any) {
      throw toAuthError(err, 'Password change failed');
    }
  }

  public async resolveUserFromToken(token: string): Promise<User | null> {
    const now = Date.now();
    const cached = this.verifyCache.get(token);
    if (cached && cached.expiresAt > now) return cached.user;

    const verification = await this.kdaptAuth.verify(token);
    if (!verification.valid || !verification.user) {
      this.verifyCache.delete(token);
      return null;
    }
    const user = await this.userRepository.upsertFromAuth({
      externalId: verification.user.id,
      email: verification.user.email,
      fullName: verification.user.full_name,
      isAdmin: verification.user.is_admin,
    });

    // Drop expired entries so the map stays bounded by live sessions.
    for (const [key, entry] of this.verifyCache) {
      if (entry.expiresAt <= now) this.verifyCache.delete(key);
    }
    this.verifyCache.set(token, { user, expiresAt: now + VERIFY_CACHE_TTL_MS });
    return user;
  }
}
