import {
  ISavedFullReportRepository,
  SavedFullReport,
  SavedFullReportGroupByConfig,
} from '@server/repositories';
import { getLogger } from '@server/utils';

const logger = getLogger('SavedFullReportService');

export interface CreateSavedFullReportInput {
  name: string;
  description?: string;
  threadResponseId: number;
  groupByConfig?: SavedFullReportGroupByConfig | null;
  rowsPerPage?: number | null;
}

export interface UpdateSavedFullReportInput {
  name?: string;
  description?: string;
  groupByConfig?: SavedFullReportGroupByConfig | null;
  rowsPerPage?: number | null;
}

export interface ISavedFullReportService {
  getProjectFullReports(projectId: number): Promise<SavedFullReport[]>;
  getFullReport(id: number): Promise<SavedFullReport | null>;
  createFullReport(
    projectId: number,
    input: CreateSavedFullReportInput,
  ): Promise<SavedFullReport>;
  updateFullReport(
    id: number,
    input: UpdateSavedFullReportInput,
  ): Promise<SavedFullReport>;
  deleteFullReport(id: number): Promise<boolean>;
}

export class SavedFullReportService implements ISavedFullReportService {
  private savedFullReportRepository: ISavedFullReportRepository;

  constructor({
    savedFullReportRepository,
  }: {
    savedFullReportRepository: ISavedFullReportRepository;
  }) {
    this.savedFullReportRepository = savedFullReportRepository;
  }

  public async getProjectFullReports(
    projectId: number,
  ): Promise<SavedFullReport[]> {
    return this.savedFullReportRepository.findByProject(projectId);
  }

  public async getFullReport(id: number): Promise<SavedFullReport | null> {
    return this.savedFullReportRepository.findOneBy({ id });
  }

  public async createFullReport(
    projectId: number,
    input: CreateSavedFullReportInput,
  ): Promise<SavedFullReport> {
    logger.debug(
      `Creating saved Full Report "${input.name}" for project ${projectId}`,
    );
    return this.savedFullReportRepository.createOne({
      projectId,
      name: input.name,
      description: input.description ?? null,
      threadResponseId: input.threadResponseId,
      groupByConfig: input.groupByConfig ?? null,
      rowsPerPage: input.rowsPerPage ?? null,
    });
  }

  public async updateFullReport(
    id: number,
    input: UpdateSavedFullReportInput,
  ): Promise<SavedFullReport> {
    logger.debug(`Updating saved Full Report ${id}`);
    return this.savedFullReportRepository.updateOne(id, input);
  }

  public async deleteFullReport(id: number): Promise<boolean> {
    logger.debug(`Deleting saved Full Report ${id}`);
    const deleted = await this.savedFullReportRepository.deleteOne(id);
    return deleted > 0;
  }
}
