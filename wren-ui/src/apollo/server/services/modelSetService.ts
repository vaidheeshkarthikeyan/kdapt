import { getLogger } from '@server/utils';
import {
  IDataSourceRepository,
  DataSource,
} from '@server/repositories/dataSourceRepository';
import { IProjectRepository, Project } from '@server/repositories/projectRepository';
import { IUserProjectRoleRepository } from '@server/repositories/userProjectRoleRepository';
import { IRoleRepository } from '@server/repositories/roleRepository';

const logger = getLogger('ModelSetService');

export interface ModelSetSummary extends Project {
  dataSource?: DataSource;
}

export interface IModelSetService {
  list(userId: number | null, isAdmin: boolean): Promise<ModelSetSummary[]>;
  create(input: {
    displayName: string;
    catalog?: string;
    schema?: string;
    dataSourceId: number;
    createdByUserId?: number | null;
    initialOwnerRole?: string;
  }): Promise<Project>;
  rename(modelSetId: number, displayName: string): Promise<Project>;
  delete(modelSetId: number): Promise<void>;
  getById(modelSetId: number): Promise<ModelSetSummary | null>;
}

export class ModelSetService implements IModelSetService {
  constructor(
    private projectRepository: IProjectRepository,
    private dataSourceRepository: IDataSourceRepository,
    private userProjectRoleRepository: IUserProjectRoleRepository,
    private roleRepository: IRoleRepository,
  ) {}

  public async list(
    userId: number | null,
    isAdmin: boolean,
  ): Promise<ModelSetSummary[]> {
    const projects = await this.projectRepository.findAll({ order: 'id' });
    const dataSources = await this.dataSourceRepository.findAll();
    const dsMap = new Map(dataSources.map((d) => [d.id, d]));
    const enriched = projects.map((p: any) => ({
      ...p,
      dataSource: p.dataSourceId ? dsMap.get(p.dataSourceId) : undefined,
    }));

    if (isAdmin || userId === null) return enriched;

    const memberships =
      await this.userProjectRoleRepository.findAllForUser(userId);
    const allowedIds = new Set(memberships.map((m) => m.projectId));
    return enriched.filter((p) => allowedIds.has(p.id));
  }

  public async create(input: {
    displayName: string;
    catalog?: string;
    schema?: string;
    dataSourceId: number;
    createdByUserId?: number | null;
    initialOwnerRole?: string;
  }): Promise<Project> {
    const ds = await this.dataSourceRepository.findOneBy({ id: input.dataSourceId });
    if (!ds) {
      throw new Error(`Data source ${input.dataSourceId} not found`);
    }
    const created = await this.projectRepository.createOne({
      displayName: input.displayName,
      catalog: input.catalog ?? 'wrenai',
      schema: input.schema ?? 'public',
      // Bridge fields mirrored from data_source until Phase 1f cleanup
      // drops these columns from project. Lets direct projectRepository
      // .findOneBy callers continue to see the connection without going
      // through getCurrentProject's JOIN.
      type: ds.type as any,
      version: ds.version as any,
      sampleDataset: ds.sampleDataset as any,
      connectionInfo: ds.connectionInfo as any,
      // New canonical FK
      dataSourceId: input.dataSourceId,
      createdByUserId: input.createdByUserId ?? null,
    } as any);
    if (input.createdByUserId && input.initialOwnerRole) {
      const role = await this.roleRepository.findByName(input.initialOwnerRole);
      if (role) {
        await this.userProjectRoleRepository.upsertAssignment(
          input.createdByUserId,
          created.id,
          role.id,
        );
      } else {
        logger.warn(
          `Initial role '${input.initialOwnerRole}' not found — skipping owner role assignment`,
        );
      }
    }
    return created;
  }

  public async rename(modelSetId: number, displayName: string): Promise<Project> {
    return this.projectRepository.updateOne(modelSetId, { displayName });
  }

  public async delete(modelSetId: number): Promise<void> {
    await this.projectRepository.deleteOne(modelSetId);
  }

  public async getById(modelSetId: number): Promise<ModelSetSummary | null> {
    const p: any = await this.projectRepository.findOneBy({ id: modelSetId });
    if (!p) return null;
    const ds = p.dataSourceId
      ? await this.dataSourceRepository.findOneBy({ id: p.dataSourceId })
      : undefined;
    return { ...p, dataSource: ds ?? undefined };
  }
}
