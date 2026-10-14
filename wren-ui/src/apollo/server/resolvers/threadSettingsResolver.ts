import { IContext } from '@server/types';
import { getLogger } from '@server/utils';
import { ThreadSettings } from '@server/repositories/threadSettingsRepository';

const logger = getLogger('ThreadSettingsResolver');
logger.level = 'debug';

export class ThreadSettingsResolver {
  constructor() {
    this.setThreadSettings = this.setThreadSettings.bind(this);
    this.refreshThreadCache = this.refreshThreadCache.bind(this);
    this.getThreadNestedResolver = this.getThreadNestedResolver.bind(this);
    this.getThreadSettings = this.getThreadSettings.bind(this);
  }

  public async setThreadSettings(
    _root: any,
    args: { threadId: number; data: any },
    ctx: IContext,
  ): Promise<ThreadSettings & { nextScheduledAt?: string | null }> {
    const { threadId, data } = args;
    const settings = await ctx.threadSettingsService.upsert(threadId, data);
    return this.toGqlSettings(settings);
  }

  public async refreshThreadCache(
    _root: any,
    args: { threadId: number },
    ctx: IContext,
  ): Promise<any> {
    const { threadId } = args;

    // get latest response for the thread
    const responses = await ctx.askingService.getResponsesWithThread(threadId);
    if (!responses || responses.length === 0) {
      throw new Error(`No responses found for thread ${threadId}`);
    }
    const latest = responses.sort((a, b) => b.id - a.id)[0];
    if (!latest?.sql) {
      // nothing to refresh if there's no SQL
      return latest;
    }

    const project = await ctx.projectService.getCurrentProject();
    const deployment = await ctx.deployService.getLastDeployment(project.id);
    const mdl = deployment.manifest;

    // Warm/override cache for the latest SQL
    await ctx.queryService.preview(latest.sql, {
      project,
      manifest: mdl,
      cacheEnabled: true,
      refresh: true,
    });

    // Append a new thread response with the same question and SQL
    const created = await ctx.askingService.createThreadResponse(
      { question: latest.question, sql: latest.sql },
      threadId,
    );

    // Trigger text-based answer generation for the new response and return the updated one
    try {
      const updated = await ctx.askingService.generateThreadResponseAnswer(
        created.id,
        { language: (project as any)?.language },
      );
      return updated as any;
    } catch (e) {
      logger.error(
        `Failed to trigger answer generation for response ${created.id}: ${e?.message || e}`,
      );
      // Fallback: return the created response if generation failed
      return created as any;
    }
  }

  public getThreadNestedResolver() {
    return {
      settings: async (
        parent: { id: number },
        _args: any,
        ctx: IContext,
      ): Promise<
        (ThreadSettings & { nextScheduledAt?: string | null }) | null
      > => {
        return ctx.threadSettingsRepository
          .findOneByThreadId(parent.id)
          .then((s) => (s ? this.toGqlSettings(s) : null));
      },
    };
  }

  public async getThreadSettings(
    _root: any,
    args: { threadId: number },
    ctx: IContext,
  ): Promise<(ThreadSettings & { nextScheduledAt?: string | null }) | null> {
    const { threadId } = args;
    const s = await ctx.threadSettingsRepository.findOneByThreadId(threadId);
    return s ? this.toGqlSettings(s) : null;
  }

  private toGqlSettings(
    s: ThreadSettings,
  ): ThreadSettings & { nextScheduledAt?: string | null } {
    return {
      ...s,
      nextScheduledAt: s.nextScheduledAt
        ? new Date(s.nextScheduledAt).toISOString()
        : null,
    } as any;
  }
}
