import { IContext } from '@server/types';
import { SavedDrillDown } from '@server/repositories';
import {
  CreateSavedDrillDownInput,
  UpdateSavedDrillDownInput,
} from '@server/services/savedDrillDownService';
import { getLogger } from '@server/utils';

const logger = getLogger('SavedDrillDownResolver');

export class SavedDrillDownResolver {
  constructor() {
    this.listSavedDrillDowns = this.listSavedDrillDowns.bind(this);
    this.getSavedDrillDown = this.getSavedDrillDown.bind(this);
    this.createSavedDrillDown = this.createSavedDrillDown.bind(this);
    this.updateSavedDrillDown = this.updateSavedDrillDown.bind(this);
    this.deleteSavedDrillDown = this.deleteSavedDrillDown.bind(this);
  }

  public async listSavedDrillDowns(
    _root: any,
    _args: any,
    ctx: IContext,
  ): Promise<SavedDrillDown[]> {
    const project = await ctx.projectService.getCurrentProject();
    return ctx.savedDrillDownService.getProjectDrillDowns(project.id);
  }

  public async getSavedDrillDown(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<SavedDrillDown> {
    const r = await ctx.savedDrillDownService.getDrillDown(args.where.id);
    if (!r) throw new Error(`Saved Drill Down not found: ${args.where.id}`);
    return r;
  }

  public async createSavedDrillDown(
    _root: any,
    args: { data: CreateSavedDrillDownInput },
    ctx: IContext,
  ): Promise<SavedDrillDown> {
    const project = await ctx.projectService.getCurrentProject();
    try {
      return await ctx.savedDrillDownService.createDrillDown(
        project.id,
        args.data,
      );
    } catch (error) {
      logger.error(`Failed to create saved Drill Down: ${error.message}`);
      throw error;
    }
  }

  public async updateSavedDrillDown(
    _root: any,
    args: { where: { id: number }; data: UpdateSavedDrillDownInput },
    ctx: IContext,
  ): Promise<SavedDrillDown> {
    const r = await ctx.savedDrillDownService.getDrillDown(args.where.id);
    if (!r) throw new Error(`Saved Drill Down not found: ${args.where.id}`);
    return ctx.savedDrillDownService.updateDrillDown(args.where.id, args.data);
  }

  public async deleteSavedDrillDown(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<boolean> {
    const r = await ctx.savedDrillDownService.getDrillDown(args.where.id);
    if (!r) throw new Error(`Saved Drill Down not found: ${args.where.id}`);
    return ctx.savedDrillDownService.deleteDrillDown(args.where.id);
  }
}
