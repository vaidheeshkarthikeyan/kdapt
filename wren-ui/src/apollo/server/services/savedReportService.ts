import { ISavedReportRepository, SavedReport } from '@server/repositories';
import { getLogger } from '@server/utils';

const logger = getLogger('SavedReportService');

export interface CreateSavedReportInput {
  name: string;
  description?: string;
  threadResponseId: number;
  templateId: number;
}

export interface UpdateSavedReportInput {
  name?: string;
  description?: string;
  templateId?: number;
}

export interface ISavedReportService {
  getProjectReports(projectId: number): Promise<SavedReport[]>;
  getReport(id: number): Promise<SavedReport | null>;
  createReport(
    projectId: number,
    input: CreateSavedReportInput,
  ): Promise<SavedReport>;
  updateReport(id: number, input: UpdateSavedReportInput): Promise<SavedReport>;
  deleteReport(id: number): Promise<boolean>;
}

export class SavedReportService implements ISavedReportService {
  private savedReportRepository: ISavedReportRepository;

  constructor({
    savedReportRepository,
  }: {
    savedReportRepository: ISavedReportRepository;
  }) {
    this.savedReportRepository = savedReportRepository;
  }

  public async getProjectReports(projectId: number): Promise<SavedReport[]> {
    return this.savedReportRepository.findByProject(projectId);
  }

  public async getReport(id: number): Promise<SavedReport | null> {
    return this.savedReportRepository.findOneBy({ id });
  }

  public async createReport(
    projectId: number,
    input: CreateSavedReportInput,
  ): Promise<SavedReport> {
    logger.debug(
      `Creating saved report "${input.name}" for project ${projectId}`,
    );
    return this.savedReportRepository.createOne({
      projectId,
      name: input.name,
      description: input.description ?? null,
      threadResponseId: input.threadResponseId,
      templateId: input.templateId,
    });
  }

  public async updateReport(
    id: number,
    input: UpdateSavedReportInput,
  ): Promise<SavedReport> {
    logger.debug(`Updating saved report ${id}`);
    return this.savedReportRepository.updateOne(id, input);
  }

  public async deleteReport(id: number): Promise<boolean> {
    logger.debug(`Deleting saved report ${id}`);
    const deleted = await this.savedReportRepository.deleteOne(id);
    return deleted > 0;
  }
}
