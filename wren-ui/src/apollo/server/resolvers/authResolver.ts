import { IContext } from '@server/types';
import { getRequestScope } from '@server/utils/requestScope';

export class AuthResolver {
  constructor() {
    this.signup = this.signup.bind(this);
    this.login = this.login.bind(this);
    this.logout = this.logout.bind(this);
    this.me = this.me.bind(this);
    this.changePassword = this.changePassword.bind(this);
  }

  public async signup(
    _root: any,
    args: { data: { email: string; password: string; fullName?: string } },
    ctx: IContext,
  ) {
    const user = await ctx.authService.signup(args.data);
    return user;
  }

  public async login(
    _root: any,
    args: { data: { email: string; password: string } },
    ctx: IContext,
  ) {
    const result = await ctx.authService.login(args.data);
    getRequestScope()?.setSessionCookie?.(result.accessToken, result.expiresAt);
    return {
      accessToken: result.accessToken,
      expiresAt: result.expiresAt,
      user: result.user,
    };
  }

  public async logout(_root: any, _args: any, ctx: IContext) {
    const scope = getRequestScope();
    if (scope?.bearerToken) {
      await ctx.authService.logout(scope.bearerToken);
    }
    scope?.setSessionCookie?.(null);
    return true;
  }

  public async changePassword(
    _root: any,
    args: { data: { currentPassword: string; newPassword: string } },
    ctx: IContext,
  ) {
    const token = getRequestScope()?.bearerToken;
    if (!token) {
      throw new Error('Sign in to change your password');
    }
    await ctx.authService.changePassword(token, args.data);
    return true;
  }

  public async me(_root: any, _args: any, _ctx: IContext) {
    const scope = getRequestScope();
    return scope?.user ?? null;
  }
}
