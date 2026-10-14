import { IContext } from '@server/types';
import {
  getRequestScope,
  requirePermission,
} from '@server/utils/requestScope';

export class ModelSetResolver {
  constructor() {
    this.listModelSets = this.listModelSets.bind(this);
    this.modelSet = this.modelSet.bind(this);
    this.activeModelSet = this.activeModelSet.bind(this);
    this.createModelSet = this.createModelSet.bind(this);
    this.renameModelSet = this.renameModelSet.bind(this);
    this.deleteModelSet = this.deleteModelSet.bind(this);
    this.setActiveModelSet = this.setActiveModelSet.bind(this);
  }

  public async listModelSets(_root: any, _args: any, ctx: IContext) {
    const scope = getRequestScope();
    const userId = scope?.user?.id ?? null;
    const isAdmin = scope?.user?.isAdmin ?? true; // anonymous = full access
    return ctx.modelSetService.list(userId, isAdmin);
  }

  public async modelSet(
    _root: any,
    args: { id: number },
    ctx: IContext,
  ) {
    return ctx.modelSetService.getById(args.id);
  }

  public async activeModelSet(_root: any, _args: any, ctx: IContext) {
    const scope = getRequestScope();
    if (scope?.modelSetId) {
      return ctx.modelSetService.getById(scope.modelSetId);
    }
    return null;
  }

  public async createModelSet(
    _root: any,
    args: {
      data: {
        displayName: string;
        catalog?: string;
        schema?: string;
        dataSourceId: number;
      };
    },
    ctx: IContext,
  ) {
    requirePermission('admin');
    const scope = getRequestScope();
    return ctx.modelSetService.create({
      ...args.data,
      createdByUserId: scope?.user?.id ?? null,
      initialOwnerRole: scope?.user ? 'ADMIN' : undefined,
    });
  }

  public async renameModelSet(
    _root: any,
    args: { where: { id: number }; data: { displayName: string } },
    ctx: IContext,
  ) {
    requirePermission('admin');
    return ctx.modelSetService.rename(args.where.id, args.data.displayName);
  }

  public async deleteModelSet(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ) {
    requirePermission('admin');
    await ctx.modelSetService.delete(args.where.id);
    return true;
  }

  public async setActiveModelSet(
    _root: any,
    args: { id: number },
    ctx: IContext,
  ) {
    const scope = getRequestScope();
    if (scope?.user) {
      await ctx.userService.setLastActiveProject(scope.user.id, args.id);
    }
    // Active selection is also propagated by the client-side via the
    // X-Model-Set-Id header on the next request — this just persists the
    // user's preference for restoration after relogin.
    return ctx.modelSetService.getById(args.id);
  }
}
