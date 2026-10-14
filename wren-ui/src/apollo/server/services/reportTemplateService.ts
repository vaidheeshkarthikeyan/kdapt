import {
  IReportTemplateRepository,
  ReportTemplate,
} from '@server/repositories';
import {
  ReportTemplateConfig,
  BUILT_IN_TEMPLATES,
} from '@server/data/reportTemplates';
import { getLogger } from '@server/utils';

const logger = getLogger('ReportTemplateService');

export interface CreateReportTemplateInput {
  name: string;
  config: ReportTemplateConfig;
}

export interface UpdateReportTemplateInput {
  name?: string;
  config?: ReportTemplateConfig;
}

export interface IReportTemplateService {
  getProjectTemplates(projectId: number): Promise<ReportTemplate[]>;
  getTemplate(id: number): Promise<ReportTemplate | null>;
  createTemplate(
    projectId: number,
    input: CreateReportTemplateInput,
  ): Promise<ReportTemplate>;
  updateTemplate(
    id: number,
    input: UpdateReportTemplateInput,
  ): Promise<ReportTemplate>;
  deleteTemplate(id: number): Promise<boolean>;
  duplicateTemplate(id: number, projectId: number): Promise<ReportTemplate>;
  ensureBuiltInTemplates(projectId: number): Promise<void>;
}

export class ReportTemplateService implements IReportTemplateService {
  private reportTemplateRepository: IReportTemplateRepository;

  constructor({
    reportTemplateRepository,
  }: {
    reportTemplateRepository: IReportTemplateRepository;
  }) {
    this.reportTemplateRepository = reportTemplateRepository;
  }

  public async getProjectTemplates(
    projectId: number,
  ): Promise<ReportTemplate[]> {
    const templates =
      await this.reportTemplateRepository.findByProject(projectId);
    // If no templates exist for this project, seed built-in ones
    if (templates.length === 0) {
      await this.ensureBuiltInTemplates(projectId);
      return this.reportTemplateRepository.findByProject(projectId);
    }
    return templates;
  }

  public async getTemplate(id: number): Promise<ReportTemplate | null> {
    return this.reportTemplateRepository.findOneBy({ id });
  }

  public async createTemplate(
    projectId: number,
    input: CreateReportTemplateInput,
  ): Promise<ReportTemplate> {
    logger.debug(
      `Creating report template "${input.name}" for project ${projectId}`,
    );
    return this.reportTemplateRepository.createOne({
      projectId,
      name: input.name,
      isBuiltIn: false,
      config: input.config,
    });
  }

  public async updateTemplate(
    id: number,
    input: UpdateReportTemplateInput,
  ): Promise<ReportTemplate> {
    logger.debug(`Updating report template ${id}`);
    return this.reportTemplateRepository.updateOne(id, input);
  }

  public async deleteTemplate(id: number): Promise<boolean> {
    logger.debug(`Deleting report template ${id}`);
    const deleted = await this.reportTemplateRepository.deleteOne(id);
    return deleted > 0;
  }

  public async duplicateTemplate(
    id: number,
    projectId: number,
  ): Promise<ReportTemplate> {
    const source = await this.reportTemplateRepository.findOneBy({ id });
    if (!source) {
      throw new Error(`Report template not found: ${id}`);
    }
    logger.debug(`Duplicating report template "${source.name}" (id=${id})`);
    return this.reportTemplateRepository.createOne({
      projectId,
      name: `${source.name} (copy)`,
      isBuiltIn: false,
      config: source.config,
    });
  }

  public async ensureBuiltInTemplates(projectId: number): Promise<void> {
    const existing = await this.reportTemplateRepository.findAllBy({
      projectId,
      isBuiltIn: true,
    });
    if (existing.length > 0) return;

    logger.debug(`Seeding built-in templates for project ${projectId}`);
    const rows = BUILT_IN_TEMPLATES.map((t) => ({
      projectId,
      name: t.name,
      isBuiltIn: true,
      config: t.config,
    }));
    await this.reportTemplateRepository.createMany(rows);
  }
}
