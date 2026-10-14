import { IContext } from '@server/types';
import { SavedFullReport } from '@server/repositories';
import {
  CreateSavedFullReportInput,
  UpdateSavedFullReportInput,
} from '@server/services/savedFullReportService';
import { getLogger } from '@server/utils';

const logger = getLogger('SavedFullReportResolver');

export class SavedFullReportResolver {
  constructor() {
    this.listSavedFullReports = this.listSavedFullReports.bind(this);
    this.getSavedFullReport = this.getSavedFullReport.bind(this);
    this.createSavedFullReport = this.createSavedFullReport.bind(this);
    this.updateSavedFullReport = this.updateSavedFullReport.bind(this);
    this.deleteSavedFullReport = this.deleteSavedFullReport.bind(this);
  }

  public async listSavedFullReports(
    _root: any,
    _args: any,
    ctx: IContext,
  ): Promise<SavedFullReport[]> {
    const project = await ctx.projectService.getCurrentProject();
    return ctx.savedFullReportService.getProjectFullReports(project.id);
  }

  public async getSavedFullReport(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<SavedFullReport> {
    const r = await ctx.savedFullReportService.getFullReport(args.where.id);
    if (!r) throw new Error(`Saved Full Report not found: ${args.where.id}`);
    return r;
  }

  public async createSavedFullReport(
    _root: any,
    args: { data: CreateSavedFullReportInput },
    ctx: IContext,
  ): Promise<SavedFullReport> {
    const project = await ctx.projectService.getCurrentProject();
    try {
      return await ctx.savedFullReportService.createFullReport(
        project.id,
        args.data,
      );
    } catch (error) {
      logger.error(`Failed to create saved Full Report: ${error.message}`);
      throw error;
    }
  }

  public async updateSavedFullReport(
    _root: any,
    args: { where: { id: number }; data: UpdateSavedFullReportInput },
    ctx: IContext,
  ): Promise<SavedFullReport> {
    const r = await ctx.savedFullReportService.getFullReport(args.where.id);
    if (!r) throw new Error(`Saved Full Report not found: ${args.where.id}`);
    return ctx.savedFullReportService.updateFullReport(args.where.id, args.data);
  }

  public async deleteSavedFullReport(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<boolean> {
    const r = await ctx.savedFullReportService.getFullReport(args.where.id);
    if (!r) throw new Error(`Saved Full Report not found: ${args.where.id}`);
    return ctx.savedFullReportService.deleteFullReport(args.where.id);
  }
}
