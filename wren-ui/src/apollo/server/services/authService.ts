import { getLogger } from '@server/utils';
import { IKdaptAuthAdaptor, KdaptAuthLoginResponse } from '@server/adaptors/kdaptAuthAdaptor';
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
  login(input: {
    email: string;
    password: string;
  }): Promise<AuthLoginResult>;
  logout(token: string): Promise<void>;
  resolveUserFromToken(token: string): Promise<User | null>;
}

export class AuthService implements IAuthService {
  constructor(
    private kdaptAuth: IKdaptAuthAdaptor,
    private userRepository: IUserRepository,
  ) {}

  public async signup(input: {
    email: string;
    password: string;
    fullName?: string;
  }): Promise<User> {
    const remote = await this.kdaptAuth.signup(input);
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
    const remote: KdaptAuthLoginResponse = await this.kdaptAuth.login(input);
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
    try {
      await this.kdaptAuth.logout(token);
    } catch (err: any) {
      logger.warn(`Logout failed at auth service: ${err.message}`);
    }
  }

  public async resolveUserFromToken(token: string): Promise<User | null> {
    const verification = await this.kdaptAuth.verify(token);
    if (!verification.valid || !verification.user) return null;
    return this.userRepository.upsertFromAuth({
      externalId: verification.user.id,
      email: verification.user.email,
      fullName: verification.user.full_name,
      isAdmin: verification.user.is_admin,
    });
  }
}
