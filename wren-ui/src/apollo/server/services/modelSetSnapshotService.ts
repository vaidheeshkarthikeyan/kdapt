import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { getLogger } from '@server/utils';
import { IProjectRepository } from '../repositories/projectRepository';
import { IModelRepository, Model } from '../repositories/modelRepository';
import {
  IModelColumnRepository,
  ModelColumn,
} from '../repositories/modelColumnRepository';
import { IRelationRepository } from '../repositories/relationshipRepository';
import { IViewRepository } from '../repositories/viewRepository';

const logger = getLogger('ModelSetSnapshotService');
logger.level = 'debug';

// KDAPT multi-model: post-deploy snapshots persist every ModelSet's UI-side
// metadata (custom display names, descriptions, calculated fields, relations,
// views) to /app/data/modelsets/ so a Qdrant wipe or accidental re-onboarding
// can be undone without re-typing the customisations.
//
// Snapshots are auto-written on every successful deploy. Restore (Flavor A)
// applies the snapshot to an EXISTING project — it matches rows by stable
// source identifiers (sourceTableName / sourceColumnName) and overlays the
// saved metadata. It does NOT create new tables or change the data source
// connection; the user must have re-onboarded the same data source first.

const SNAPSHOT_VERSION = 1;
const SNAPSHOT_DIR =
  process.env.MODELSET_SNAPSHOT_DIR || '/app/data/modelsets';
const RETENTION_PER_PROJECT = Math.max(
  1,
  parseInt(process.env.MODELSET_SNAPSHOT_RETENTION || '10', 10) || 10,
);

interface SerializedColumn {
  sourceColumnName: string;
  referenceName: string;
  displayName: string;
  type: string;
  notNull: boolean;
  isPk: boolean;
  isCalculated: boolean;
  aggregation?: string | null;
  // Calculated-field lineage stores DB-IDs in the live row. We don't try to
  // remap those on restore — calculated fields are restored only if the same
  // source columns exist and the lineage can be re-resolved. For now we just
  // round-trip the raw values; the restore step skips calc fields whose
  // lineage IDs no longer exist.
  lineage?: string | null;
  customExpression?: string | null;
  properties?: any; // parsed JSON
}

interface SerializedModel {
  sourceTableName: string;
  referenceName: string;
  displayName: string;
  refSql?: string | null;
  cached: boolean;
  refreshTime?: string | null;
  properties?: any; // parsed JSON (includes description, primaryKey)
  columns: SerializedColumn[];
}

interface SerializedRelation {
  name: string;
  joinType: string;
  fromTable: string;
  fromColumn: string;
  toTable: string;
  toColumn: string;
  properties?: any;
}

interface SerializedView {
  name: string;
  statement: string;
  cached: boolean;
  refreshTime?: string | null;
  properties?: any;
}

export interface ModelSetSnapshot {
  version: number;
  exportedAt: string;
  deployHash: string;
  projectId: number;
  project: {
    displayName: string | null;
    type: string;
    catalog?: string | null;
    schema?: string | null;
  };
  models: SerializedModel[];
  relations: SerializedRelation[];
  views: SerializedView[];
}

export interface SnapshotMetadata {
  filename: string;
  projectId: number;
  projectDisplayName: string;
  exportedAt: string;
  deployHash: string;
  modelCount: number;
  relationCount: number;
  viewCount: number;
  sizeBytes: number;
}

export interface RestoreResult {
  modelsUpdated: number;
  columnsUpdated: number;
  relationsCreated: number;
  relationsSkipped: number;
  viewsCreated: number;
  warnings: string[];
}

export interface IModelSetSnapshotService {
  exportSnapshot(projectId: number, deployHash: string): Promise<string | null>;
  list(projectId?: number): Promise<SnapshotMetadata[]>;
  read(filename: string): Promise<ModelSetSnapshot>;
  restoreToProject(
    filename: string,
    targetProjectId: number,
  ): Promise<RestoreResult>;
  delete(filename: string): Promise<boolean>;
  uploadFromContents(
    filename: string,
    contents: string,
  ): Promise<SnapshotMetadata>;
}

const parseJson = (value: string | null | undefined): any => {
  if (!value) return null;
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
};

const slugify = (name: string | null | undefined) =>
  (name || 'untitled')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 50) || 'untitled';

// Filename safety: only allow snapshots within SNAPSHOT_DIR with a .json
// extension and no path separators. Prevents path traversal via the
// filename argument of restore/delete.
const sanitizeFilename = (filename: string): string => {
  if (
    !filename ||
    filename.includes('/') ||
    filename.includes('\\') ||
    filename.includes('..') ||
    !filename.endsWith('.json')
  ) {
    throw new Error(`Invalid snapshot filename: ${filename}`);
  }
  return filename;
};

export class ModelSetSnapshotService implements IModelSetSnapshotService {
  private projectRepository: IProjectRepository;
  private modelRepository: IModelRepository;
  private modelColumnRepository: IModelColumnRepository;
  private relationRepository: IRelationRepository;
  private viewRepository: IViewRepository;

  constructor({
    projectRepository,
    modelRepository,
    modelColumnRepository,
    relationRepository,
    viewRepository,
  }: {
    projectRepository: IProjectRepository;
    modelRepository: IModelRepository;
    modelColumnRepository: IModelColumnRepository;
    relationRepository: IRelationRepository;
    viewRepository: IViewRepository;
  }) {
    this.projectRepository = projectRepository;
    this.modelRepository = modelRepository;
    this.modelColumnRepository = modelColumnRepository;
    this.relationRepository = relationRepository;
    this.viewRepository = viewRepository;
  }

  public async exportSnapshot(
    projectId: number,
    deployHash: string,
  ): Promise<string | null> {
    try {
      await fs.mkdir(SNAPSHOT_DIR, { recursive: true });

      const project = await this.projectRepository.findOneBy({
        id: projectId,
      } as any);
      if (!project) {
        logger.warn(`exportSnapshot: project ${projectId} not found, skipping`);
        return null;
      }

      const models = await this.modelRepository.findAllBy({
        projectId,
      } as any);
      const columns =
        models.length === 0
          ? []
          : await this.modelColumnRepository.findColumnsByModelIds(
              models.map((m) => m.id),
            );
      const relationsRaw =
        await this.relationRepository.findRelationInfoBy({ projectId });
      const views = await this.viewRepository.findAllBy({
        projectId,
      } as any);

      const serializedModels: SerializedModel[] = models.map((m) => ({
        sourceTableName: m.sourceTableName,
        referenceName: m.referenceName,
        displayName: m.displayName,
        refSql: m.refSql ?? null,
        cached: !!m.cached,
        refreshTime: m.refreshTime ?? null,
        properties: parseJson(m.properties),
        columns: columns
          .filter((c) => c.modelId === m.id)
          .map((c) => this.serializeColumn(c)),
      }));

      const serializedRelations: SerializedRelation[] = relationsRaw.map(
        (r) => ({
          name: r.name,
          joinType: r.joinType,
          fromTable: this.lookupTable(r.fromModelId, models),
          fromColumn: this.lookupColumn(r.fromColumnId, columns),
          toTable: this.lookupTable(r.toModelId, models),
          toColumn: this.lookupColumn(r.toColumnId, columns),
          properties: parseJson(r.properties),
        }),
      );

      const serializedViews: SerializedView[] = views.map((v) => ({
        name: v.name,
        statement: v.statement,
        cached: !!v.cached,
        refreshTime: v.refreshTime ?? null,
        properties: parseJson(v.properties),
      }));

      const snapshot: ModelSetSnapshot = {
        version: SNAPSHOT_VERSION,
        exportedAt: new Date().toISOString(),
        deployHash,
        projectId,
        project: {
          displayName: (project as any).displayName ?? null,
          type: (project as any).type,
          catalog: (project as any).catalog ?? null,
          schema: (project as any).schema ?? null,
        },
        models: serializedModels,
        relations: serializedRelations,
        views: serializedViews,
      };

      const timestamp = snapshot.exportedAt.replace(/[:.]/g, '-');
      const filename = `${projectId}-${slugify(snapshot.project.displayName)}-${timestamp}.json`;
      const filepath = path.join(SNAPSHOT_DIR, filename);
      await fs.writeFile(filepath, JSON.stringify(snapshot, null, 2), 'utf8');
      logger.info(
        `exportSnapshot: wrote ${filename} (${serializedModels.length} models, ${serializedRelations.length} relations, ${serializedViews.length} views)`,
      );

      await this.enforceRetention(projectId);

      return filename;
    } catch (err: any) {
      logger.warn(`exportSnapshot(${projectId}) failed: ${err?.message ?? err}`);
      return null;
    }
  }

  public async list(projectId?: number): Promise<SnapshotMetadata[]> {
    try {
      await fs.mkdir(SNAPSHOT_DIR, { recursive: true });
      const entries = await fs.readdir(SNAPSHOT_DIR);
      const results: SnapshotMetadata[] = [];
      for (const filename of entries) {
        if (!filename.endsWith('.json')) continue;
        try {
          const filepath = path.join(SNAPSHOT_DIR, filename);
          const [stat, contents] = await Promise.all([
            fs.stat(filepath),
            fs.readFile(filepath, 'utf8'),
          ]);
          const snap = JSON.parse(contents) as ModelSetSnapshot;
          if (typeof projectId === 'number' && snap.projectId !== projectId) {
            continue;
          }
          results.push({
            filename,
            projectId: snap.projectId,
            projectDisplayName: snap.project?.displayName ?? 'Untitled',
            exportedAt: snap.exportedAt,
            deployHash: snap.deployHash,
            modelCount: snap.models?.length ?? 0,
            relationCount: snap.relations?.length ?? 0,
            viewCount: snap.views?.length ?? 0,
            sizeBytes: stat.size,
          });
        } catch (err: any) {
          logger.warn(
            `list: skipping unreadable snapshot ${filename}: ${err?.message ?? err}`,
          );
        }
      }
      // newest first
      results.sort((a, b) => (a.exportedAt < b.exportedAt ? 1 : -1));
      return results;
    } catch (err: any) {
      logger.warn(`list failed: ${err?.message ?? err}`);
      return [];
    }
  }

  public async read(filename: string): Promise<ModelSetSnapshot> {
    const safe = sanitizeFilename(filename);
    const contents = await fs.readFile(path.join(SNAPSHOT_DIR, safe), 'utf8');
    return JSON.parse(contents) as ModelSetSnapshot;
  }

  public async delete(filename: string): Promise<boolean> {
    const safe = sanitizeFilename(filename);
    try {
      await fs.unlink(path.join(SNAPSHOT_DIR, safe));
      return true;
    } catch (err: any) {
      logger.warn(`delete(${filename}) failed: ${err?.message ?? err}`);
      return false;
    }
  }

  public async uploadFromContents(
    requestedFilename: string,
    contents: string,
  ): Promise<SnapshotMetadata> {
    let parsed: ModelSetSnapshot;
    try {
      parsed = JSON.parse(contents) as ModelSetSnapshot;
    } catch (err: any) {
      throw new Error(`Snapshot file is not valid JSON: ${err?.message ?? err}`);
    }
    if (
      !parsed ||
      typeof parsed.projectId !== 'number' ||
      !Array.isArray(parsed.models)
    ) {
      throw new Error(
        'Snapshot file is missing required fields (projectId, models)',
      );
    }
    await fs.mkdir(SNAPSHOT_DIR, { recursive: true });
    const base = sanitizeFilename(
      requestedFilename.replace(/[^A-Za-z0-9._-]+/g, '_'),
    );
    // If the chosen name collides, append the export timestamp.
    let target = base;
    try {
      await fs.access(path.join(SNAPSHOT_DIR, target));
      const stamp = (parsed.exportedAt || new Date().toISOString()).replace(
        /[:.]/g,
        '-',
      );
      target = base.replace(/\.json$/, `-${stamp}.json`);
    } catch {
      // no collision
    }
    await fs.writeFile(path.join(SNAPSHOT_DIR, target), contents, 'utf8');
    const stat = await fs.stat(path.join(SNAPSHOT_DIR, target));
    return {
      filename: target,
      projectId: parsed.projectId,
      projectDisplayName: parsed.project?.displayName ?? 'Untitled',
      exportedAt: parsed.exportedAt,
      deployHash: parsed.deployHash,
      modelCount: parsed.models?.length ?? 0,
      relationCount: parsed.relations?.length ?? 0,
      viewCount: parsed.views?.length ?? 0,
      sizeBytes: stat.size,
    };
  }

  public async restoreToProject(
    filename: string,
    targetProjectId: number,
  ): Promise<RestoreResult> {
    const snap = await this.read(filename);
    const warnings: string[] = [];

    // Pull current state of the target project.
    const targetModels = await this.modelRepository.findAllBy({
      projectId: targetProjectId,
    } as any);
    const targetColumns =
      targetModels.length === 0
        ? []
        : await this.modelColumnRepository.findColumnsByModelIds(
            targetModels.map((m) => m.id),
          );

    let modelsUpdated = 0;
    let columnsUpdated = 0;

    // Index target rows by stable source names.
    const modelBySource = new Map<string, Model>();
    targetModels.forEach((m) => modelBySource.set(m.sourceTableName, m));
    const colBySource = new Map<string, ModelColumn>();
    targetColumns.forEach((c) =>
      colBySource.set(`${c.modelId}|${c.sourceColumnName}`, c),
    );

    for (const sm of snap.models) {
      const target = modelBySource.get(sm.sourceTableName);
      if (!target) {
        warnings.push(
          `model "${sm.sourceTableName}" from snapshot not found in target project — skipped`,
        );
        continue;
      }
      const update: Partial<Model> = {};
      if (sm.displayName && sm.displayName !== target.displayName) {
        update.displayName = sm.displayName;
      }
      // properties stores description; keep target's existing properties and
      // merge snapshot's. Properties is stored as JSON string in DB.
      const targetProps = parseJson(target.properties) || {};
      const merged = { ...targetProps, ...(sm.properties || {}) };
      const mergedStr = JSON.stringify(merged);
      if (mergedStr !== (target.properties || JSON.stringify({}))) {
        update.properties = mergedStr;
      }
      if (Object.keys(update).length > 0) {
        await this.modelRepository.updateOne(target.id, update);
        modelsUpdated++;
      }

      for (const sc of sm.columns) {
        const tcol = colBySource.get(`${target.id}|${sc.sourceColumnName}`);
        if (!tcol) {
          // Calculated fields don't exist as source columns — create only
          // if both required pieces are present and not already there.
          if (sc.isCalculated) {
            warnings.push(
              `calculated field "${sc.displayName}" on "${sm.sourceTableName}" — calc-field restore not yet supported, skipped`,
            );
          } else {
            warnings.push(
              `column "${sc.sourceColumnName}" on "${sm.sourceTableName}" not found in target — skipped`,
            );
          }
          continue;
        }
        const cUpdate: Partial<ModelColumn> = {};
        if (sc.displayName && sc.displayName !== tcol.displayName) {
          cUpdate.displayName = sc.displayName;
        }
        const tprops = parseJson(tcol.properties) || {};
        const cmerged = { ...tprops, ...(sc.properties || {}) };
        const cmergedStr = JSON.stringify(cmerged);
        if (cmergedStr !== (tcol.properties || JSON.stringify({}))) {
          cUpdate.properties = cmergedStr;
        }
        if (typeof sc.isPk === 'boolean' && sc.isPk !== tcol.isPk) {
          cUpdate.isPk = sc.isPk;
        }
        if (Object.keys(cUpdate).length > 0) {
          await this.modelColumnRepository.updateOne(tcol.id, cUpdate);
          columnsUpdated++;
        }
      }
    }

    // Relations: re-fetch the target's models/columns after the metadata
    // edits above (display names changed but ids are stable) and recreate
    // any relation whose endpoints exist in the target but no relation row
    // joins them yet.
    let relationsCreated = 0;
    let relationsSkipped = 0;
    const colByPair = new Map<string, ModelColumn>();
    for (const c of targetColumns) {
      const m = targetModels.find((mm) => mm.id === c.modelId);
      if (!m) continue;
      colByPair.set(`${m.sourceTableName}|${c.sourceColumnName}`, c);
    }

    for (const r of snap.relations) {
      const fromCol = colByPair.get(`${r.fromTable}|${r.fromColumn}`);
      const toCol = colByPair.get(`${r.toTable}|${r.toColumn}`);
      if (!fromCol || !toCol) {
        relationsSkipped++;
        warnings.push(
          `relation "${r.name}" skipped — endpoint(s) not found in target (${r.fromTable}.${r.fromColumn} → ${r.toTable}.${r.toColumn})`,
        );
        continue;
      }
      const fromModel = targetModels.find((m) => m.id === fromCol.modelId)!;
      const toModel = targetModels.find((m) => m.id === toCol.modelId)!;
      const existing =
        await this.relationRepository.findExistedRelationBetweenModels({
          fromModelId: fromModel.id,
          fromColumnId: fromCol.id,
          toModelId: toModel.id,
          toColumnId: toCol.id,
        } as any);
      if (existing.length > 0) {
        relationsSkipped++;
        continue;
      }
      try {
        await this.relationRepository.createOne({
          projectId: targetProjectId,
          name: r.name,
          joinType: r.joinType,
          fromColumnId: fromCol.id,
          toColumnId: toCol.id,
          properties: r.properties
            ? JSON.stringify(r.properties)
            : null,
        } as any);
        relationsCreated++;
      } catch (err: any) {
        relationsSkipped++;
        warnings.push(
          `relation "${r.name}" insert failed: ${err?.message ?? err}`,
        );
      }
    }

    // Views: create if not present (matched by name within project).
    let viewsCreated = 0;
    const existingViews = await this.viewRepository.findAllBy({
      projectId: targetProjectId,
    } as any);
    const existingViewNames = new Set(existingViews.map((v) => v.name));
    for (const v of snap.views) {
      if (existingViewNames.has(v.name)) continue;
      try {
        await this.viewRepository.createOne({
          projectId: targetProjectId,
          name: v.name,
          statement: v.statement,
          cached: !!v.cached,
          refreshTime: v.refreshTime ?? null,
          properties: v.properties ? JSON.stringify(v.properties) : null,
        } as any);
        viewsCreated++;
      } catch (err: any) {
        warnings.push(`view "${v.name}" insert failed: ${err?.message ?? err}`);
      }
    }

    logger.info(
      `restoreToProject(target=${targetProjectId}, file=${filename}): models=${modelsUpdated}, columns=${columnsUpdated}, relations+=${relationsCreated}/${relationsSkipped} skipped, views+=${viewsCreated}, warnings=${warnings.length}`,
    );

    return {
      modelsUpdated,
      columnsUpdated,
      relationsCreated,
      relationsSkipped,
      viewsCreated,
      warnings,
    };
  }

  private serializeColumn(c: ModelColumn): SerializedColumn {
    return {
      sourceColumnName: c.sourceColumnName,
      referenceName: c.referenceName,
      displayName: c.displayName,
      type: c.type,
      notNull: !!c.notNull,
      isPk: !!c.isPk,
      isCalculated: !!c.isCalculated,
      aggregation: c.aggregation ?? null,
      lineage: c.lineage ?? null,
      customExpression: c.customExpression ?? null,
      properties: parseJson(c.properties),
    };
  }

  private lookupTable(modelId: number, models: Model[]): string {
    const m = models.find((mm) => mm.id === modelId);
    return m ? m.sourceTableName : `__unknown_model_${modelId}__`;
  }

  private lookupColumn(columnId: number, columns: ModelColumn[]): string {
    const c = columns.find((cc) => cc.id === columnId);
    return c ? c.sourceColumnName : `__unknown_column_${columnId}__`;
  }

  private async enforceRetention(projectId: number) {
    try {
      const entries = await fs.readdir(SNAPSHOT_DIR);
      // Filenames start with `{projectId}-` so we can filter without reading.
      const prefix = `${projectId}-`;
      const own = entries
        .filter((e) => e.startsWith(prefix) && e.endsWith('.json'))
        .sort(); // ISO-timestamp embedded in filename sorts chronologically
      if (own.length <= RETENTION_PER_PROJECT) return;
      const toDelete = own.slice(0, own.length - RETENTION_PER_PROJECT);
      for (const f of toDelete) {
        try {
          await fs.unlink(path.join(SNAPSHOT_DIR, f));
          logger.debug(`enforceRetention: removed old snapshot ${f}`);
        } catch (err: any) {
          logger.warn(
            `enforceRetention: failed to remove ${f}: ${err?.message ?? err}`,
          );
        }
      }
    } catch (err: any) {
      logger.warn(`enforceRetention failed: ${err?.message ?? err}`);
    }
  }
}
