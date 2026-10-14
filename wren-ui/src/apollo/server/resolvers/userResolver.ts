import { IContext } from '@server/types';
import {
  getRequestScope,
  requirePermission,
} from '@server/utils/requestScope';

export class UserResolver {
  constructor() {
    this.listUsers = this.listUsers.bind(this);
    this.inviteUser = this.inviteUser.bind(this);
    this.assignRole = this.assignRole.bind(this);
    this.removeRole = this.removeRole.bind(this);
    this.deleteUser = this.deleteUser.bind(this);
    this.listRoles = this.listRoles.bind(this);
    this.listProjectMembers = this.listProjectMembers.bind(this);
  }

  public async listUsers(_root: any, _args: any, ctx: IContext) {
    requirePermission('admin');
    return ctx.userService.listUsers();
  }

  public async inviteUser(
    _root: any,
    args: {
      data: {
        email: string;
        password: string;
        fullName?: string;
        isAdmin?: boolean;
      };
    },
    ctx: IContext,
  ) {
    requirePermission('admin');
    const scope = getRequestScope();
    if (!scope?.bearerToken) {
      throw new Error('Cannot invite users without an authenticated session');
    }
    return ctx.userService.inviteUser(scope.bearerToken, args.data);
  }

  public async assignRole(
    _root: any,
    args: { data: { userId: number; projectId: number; roleName: string } },
    ctx: IContext,
  ) {
    requirePermission('admin');
    return ctx.userService.assignRole(
      args.data.userId,
      args.data.projectId,
      args.data.roleName,
    );
  }

  public async removeRole(
    _root: any,
    args: { where: { userId: number; projectId: number } },
    ctx: IContext,
  ) {
    requirePermission('admin');
    const removed = await ctx.userService.removeRole(
      args.where.userId,
      args.where.projectId,
    );
    return removed > 0;
  }

  public async deleteUser(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ) {
    requirePermission('admin');
    const scope = getRequestScope();
    if (!scope?.bearerToken) {
      throw new Error('Cannot delete users without an authenticated session');
    }
    await ctx.userService.deleteUser(scope.bearerToken, args.where.id);
    return true;
  }

  public async listRoles(_root: any, _args: any, ctx: IContext) {
    return ctx.roleRepository.findAll({ order: 'id' });
  }

  public async listProjectMembers(
    _root: any,
    args: { projectId: number },
    ctx: IContext,
  ) {
    requirePermission('admin');
    return ctx.userService.listProjectRoles(args.projectId);
  }
}
