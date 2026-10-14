import { IContext } from '@server/types';
import { ReportTemplate } from '@server/repositories';
import {
  CreateReportTemplateInput,
  UpdateReportTemplateInput,
} from '@server/services/reportTemplateService';
import { getLogger } from '@server/utils';

const logger = getLogger('ReportTemplateResolver');

export class ReportTemplateResolver {
  constructor() {
    this.listReportTemplates = this.listReportTemplates.bind(this);
    this.getReportTemplate = this.getReportTemplate.bind(this);
    this.createReportTemplate = this.createReportTemplate.bind(this);
    this.updateReportTemplate = this.updateReportTemplate.bind(this);
    this.deleteReportTemplate = this.deleteReportTemplate.bind(this);
    this.duplicateReportTemplate = this.duplicateReportTemplate.bind(this);
  }

  public async listReportTemplates(
    _root: any,
    _args: any,
    ctx: IContext,
  ): Promise<ReportTemplate[]> {
    const project = await ctx.projectService.getCurrentProject();
    return ctx.reportTemplateService.getProjectTemplates(project.id);
  }

  public async getReportTemplate(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<ReportTemplate> {
    const template = await ctx.reportTemplateService.getTemplate(args.where.id);
    if (!template) {
      throw new Error(`Report template not found: ${args.where.id}`);
    }
    return template;
  }

  public async createReportTemplate(
    _root: any,
    args: { data: CreateReportTemplateInput },
    ctx: IContext,
  ): Promise<ReportTemplate> {
    const project = await ctx.projectService.getCurrentProject();
    try {
      return await ctx.reportTemplateService.createTemplate(
        project.id,
        args.data,
      );
    } catch (error) {
      logger.error(`Failed to create report template: ${error.message}`);
      throw error;
    }
  }

  public async updateReportTemplate(
    _root: any,
    args: { where: { id: number }; data: UpdateReportTemplateInput },
    ctx: IContext,
  ): Promise<ReportTemplate> {
    const template = await ctx.reportTemplateService.getTemplate(args.where.id);
    if (!template) {
      throw new Error(`Report template not found: ${args.where.id}`);
    }
    return ctx.reportTemplateService.updateTemplate(args.where.id, args.data);
  }

  public async deleteReportTemplate(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<boolean> {
    const template = await ctx.reportTemplateService.getTemplate(args.where.id);
    if (!template) {
      throw new Error(`Report template not found: ${args.where.id}`);
    }
    if (template.isBuiltIn) {
      throw new Error('Built-in templates cannot be deleted.');
    }
    return ctx.reportTemplateService.deleteTemplate(args.where.id);
  }

  public async duplicateReportTemplate(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ): Promise<ReportTemplate> {
    const project = await ctx.projectService.getCurrentProject();
    return ctx.reportTemplateService.duplicateTemplate(
      args.where.id,
      project.id,
    );
  }
}
