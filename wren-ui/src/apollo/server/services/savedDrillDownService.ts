import {
  ISavedDrillDownRepository,
  SavedDrillDown,
  SavedDrillDownPivotConfig,
  SavedDrillDownStackEntry,
} from '@server/repositories';
import { getLogger } from '@server/utils';

const logger = getLogger('SavedDrillDownService');

export interface CreateSavedDrillDownInput {
  name: string;
  description?: string;
  threadResponseId: number;
  pivotConfig: SavedDrillDownPivotConfig;
  drillStack?: SavedDrillDownStackEntry[] | null;
  rowsPerPage?: number | null;
}

export interface UpdateSavedDrillDownInput {
  name?: string;
  description?: string;
  pivotConfig?: SavedDrillDownPivotConfig;
  drillStack?: SavedDrillDownStackEntry[] | null;
  rowsPerPage?: number | null;
}

export interface ISavedDrillDownService {
  getProjectDrillDowns(projectId: number): Promise<SavedDrillDown[]>;
  getDrillDown(id: number): Promise<SavedDrillDown | null>;
  createDrillDown(
    projectId: number,
    input: CreateSavedDrillDownInput,
  ): Promise<SavedDrillDown>;
  updateDrillDown(
    id: number,
    input: UpdateSavedDrillDownInput,
  ): Promise<SavedDrillDown>;
  deleteDrillDown(id: number): Promise<boolean>;
}

export class SavedDrillDownService implements ISavedDrillDownService {
  private savedDrillDownRepository: ISavedDrillDownRepository;

  constructor({
    savedDrillDownRepository,
  }: {
    savedDrillDownRepository: ISavedDrillDownRepository;
  }) {
    this.savedDrillDownRepository = savedDrillDownRepository;
  }

  public async getProjectDrillDowns(
    projectId: number,
  ): Promise<SavedDrillDown[]> {
    return this.savedDrillDownRepository.findByProject(projectId);
  }

  public async getDrillDown(id: number): Promise<SavedDrillDown | null> {
    return this.savedDrillDownRepository.findOneBy({ id });
  }

  public async createDrillDown(
    projectId: number,
    input: CreateSavedDrillDownInput,
  ): Promise<SavedDrillDown> {
    logger.debug(
      `Creating saved Drill Down "${input.name}" for project ${projectId}`,
    );
    return this.savedDrillDownRepository.createOne({
      projectId,
      name: input.name,
      description: input.description ?? null,
      threadResponseId: input.threadResponseId,
      pivotConfig: input.pivotConfig,
      drillStack: input.drillStack ?? null,
      rowsPerPage: input.rowsPerPage ?? null,
    });
  }

  public async updateDrillDown(
    id: number,
    input: UpdateSavedDrillDownInput,
  ): Promise<SavedDrillDown> {
    logger.debug(`Updating saved Drill Down ${id}`);
    return this.savedDrillDownRepository.updateOne(id, input);
  }

  public async deleteDrillDown(id: number): Promise<boolean> {
    logger.debug(`Deleting saved Drill Down ${id}`);
    const deleted = await this.savedDrillDownRepository.deleteOne(id);
    return deleted > 0;
  }
}
