import { IContext } from '@server/types';
import { getLogger } from '@server/utils';
import {
  RestoreResult,
  SnapshotMetadata,
} from '@server/services/modelSetSnapshotService';

const logger = getLogger('ModelSetSnapshotResolver');
logger.level = 'debug';

// KDAPT multi-model: GraphQL surface for the Saved Models feature.
// Snapshots are auto-written on every successful deploy by the service
// layer. These resolvers expose list / restore / delete / upload for the
// Settings → Saved Models UI.

export class ModelSetSnapshotResolver {
  constructor() {
    this.listModelSetSnapshots = this.listModelSetSnapshots.bind(this);
    this.restoreModelSetFromSnapshot =
      this.restoreModelSetFromSnapshot.bind(this);
    this.deleteModelSetSnapshot = this.deleteModelSetSnapshot.bind(this);
    this.uploadModelSetSnapshot = this.uploadModelSetSnapshot.bind(this);
  }

  public async listModelSetSnapshots(
    _root: any,
    args: { projectId?: number | null },
    ctx: IContext,
  ): Promise<SnapshotMetadata[]> {
    return ctx.modelSetSnapshotService.list(
      typeof args.projectId === 'number' ? args.projectId : undefined,
    );
  }

  public async restoreModelSetFromSnapshot(
    _root: any,
    args: { data: { filename: string; targetProjectId: number } },
    ctx: IContext,
  ): Promise<RestoreResult> {
    const { filename, targetProjectId } = args.data;
    if (!filename || typeof targetProjectId !== 'number') {
      throw new Error('filename and targetProjectId are required');
    }
    const result = await ctx.modelSetSnapshotService.restoreToProject(
      filename,
      targetProjectId,
    );
    // Re-deploy so wren-ai-service re-indexes with the restored metadata.
    try {
      const { manifest } = await ctx.mdlService.makeCurrentModelMDL(
        targetProjectId,
      );
      await ctx.deployService.deploy(manifest, targetProjectId);
    } catch (err: any) {
      logger.warn(
        `restoreModelSetFromSnapshot: post-restore deploy failed for projectId=${targetProjectId}: ${err?.message ?? err}`,
      );
    }
    return result;
  }

  public async deleteModelSetSnapshot(
    _root: any,
    args: { filename: string },
    ctx: IContext,
  ): Promise<boolean> {
    return ctx.modelSetSnapshotService.delete(args.filename);
  }

  public async uploadModelSetSnapshot(
    _root: any,
    args: { data: { filename: string; contents: string } },
    ctx: IContext,
  ): Promise<SnapshotMetadata> {
    return ctx.modelSetSnapshotService.uploadFromContents(
      args.data.filename,
      args.data.contents,
    );
  }
}
