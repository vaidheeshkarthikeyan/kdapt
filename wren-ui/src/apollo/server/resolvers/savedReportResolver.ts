import { IContext } from '@server/types';
import { SavedReport } from '@server/repositories';
import {
  CreateSavedReportInput,
  UpdateSavedReportInput,
} from '@server/services/savedReportService';
import { getLogger } from '@server/utils';

const logger = getLogger('SavedReportResolver');

export class SavedReportResolver {
  constructor() {
    this.listSavedReports = this.listSavedReports.bind(this);
    this.getSavedReport = this.getSavedReport.bind(this);
    this.createSavedReport = this.createSavedReport.bind(this);
    this.updateSavedReport = this.updateSavedReport.bind(this);
    this.deleteSavedReport = this.deleteSavedReport.bind(this);
  }

  public async listSavedReports(
    _root: any,
    _args: any,
    ctx: IContext,
  ): Promise<SavedReport[]> {
    const project = await ctx.projectService.getCurrentProject();
    return ctx.savedReportService.getProjectReports(project.id);
  }

  public async getSavedReport(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<SavedReport> {
    const report = await ctx.savedReportService.getReport(args.where.id);
    if (!report) {
      throw new Error(`Saved report not found: ${args.where.id}`);
    }
    return report;
  }

  public async createSavedReport(
    _root: any,
    args: { data: CreateSavedReportInput },
    ctx: IContext,
  ): Promise<SavedReport> {
    const project = await ctx.projectService.getCurrentProject();
    try {
      return await ctx.savedReportService.createReport(project.id, args.data);
    } catch (error) {
      logger.error(`Failed to create saved report: ${error.message}`);
      throw error;
    }
  }

  public async updateSavedReport(
    _root: any,
    args: { where: { id: number }; data: UpdateSavedReportInput },
    ctx: IContext,
  ): Promise<SavedReport> {
    const report = await ctx.savedReportService.getReport(args.where.id);
    if (!report) {
      throw new Error(`Saved report not found: ${args.where.id}`);
    }
    return ctx.savedReportService.updateReport(args.where.id, args.data);
  }

  public async deleteSavedReport(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<boolean> {
    const report = await ctx.savedReportService.getReport(args.where.id);
    if (!report) {
      throw new Error(`Saved report not found: ${args.where.id}`);
    }
    return ctx.savedReportService.deleteReport(args.where.id);
  }
}
