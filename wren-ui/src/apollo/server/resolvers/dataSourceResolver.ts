import { IContext } from '@server/types';
import { requirePermission } from '@server/utils/requestScope';
import { getLogger } from '@server/utils';

const logger = getLogger('DataSourceResolver');

export class DataSourceResolver {
  constructor() {
    this.listDataSources = this.listDataSources.bind(this);
    this.dataSource = this.dataSource.bind(this);
    this.createDataSource = this.createDataSource.bind(this);
    this.updateDataSourceCredentials = this.updateDataSourceCredentials.bind(this);
    this.deleteDataSource = this.deleteDataSource.bind(this);
    this.cleanupOrphanedDataSources = this.cleanupOrphanedDataSources.bind(this);
  }

  public async listDataSources(_root: any, _args: any, ctx: IContext) {
    return ctx.dataSourceRepository.findAll({ order: 'id' });
  }

  public async dataSource(
    _root: any,
    args: { id: number },
    ctx: IContext,
  ) {
    return ctx.dataSourceRepository.findOneBy({ id: args.id });
  }

  public async createDataSource(
    _root: any,
    args: {
      data: {
        displayName: string;
        type: string;
        connectionInfo: any;
        version?: string;
        sampleDataset?: string;
      };
    },
    ctx: IContext,
  ) {
    requirePermission('admin');
    return ctx.dataSourceRepository.createOne(args.data as any);
  }

  public async updateDataSourceCredentials(
    _root: any,
    args: {
      where: { id: number };
      data: { displayName?: string; connectionInfo?: any; version?: string };
    },
    ctx: IContext,
  ) {
    requirePermission('admin');
    return ctx.dataSourceRepository.updateOne(args.where.id, args.data as any);
  }

  public async deleteDataSource(
    _root: any,
    args: { where: { id: number } },
    ctx: IContext,
  ) {
    requirePermission('admin');
    await ctx.dataSourceRepository.deleteOne(args.where.id);
    return true;
  }

  // One-shot maintenance: remove data_source rows that no project references.
  // Useful after a re-onboarding that left a stale row in the dropdown.
  public async cleanupOrphanedDataSources(
    _root: any,
    _args: any,
    ctx: IContext,
  ) {
    requirePermission('admin');
    const allDataSources = await ctx.dataSourceRepository.findAll();
    const allProjects = await ctx.projectRepository.findAll();
    const usedIds = new Set(
      allProjects
        .map((p: any) => p.dataSourceId)
        .filter((id: any) => id !== null && id !== undefined),
    );
    const orphans = allDataSources.filter((ds) => !usedIds.has(ds.id));
    for (const orphan of orphans) {
      logger.info(
        `Removing orphan data_source id=${orphan.id} (${orphan.displayName})`,
      );
      await ctx.dataSourceRepository.deleteOne(orphan.id);
    }
    return orphans.length;
  }
}
