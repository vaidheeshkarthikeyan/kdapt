import { withAuth } from '@server/utils/requestAuth';
import { NextApiRequest, NextApiResponse } from 'next';
import { components } from '@/common';
import { getLogger } from '@server/utils';
import { ApiType } from '@server/repositories/apiHistoryRepository';
import { handleApiError, ApiError } from '@/apollo/server/utils/apiUtils';
import { DEFAULT_PREVIEW_LIMIT } from '@server/services/queryService';

const logger = getLogger('API_EXPORT_CSV');
logger.level = 'debug';

const { projectService, deployService, askingService, queryService } =
  components;

const escapeCSV = (v: string) => {
  const s = String(v ?? '');
  return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
};

const formatCSVCell = (v: any) => {
  if (v === null || v === undefined) return '';
  if (typeof v === 'object' || typeof v === 'boolean') return JSON.stringify(v);
  return String(v);
};

async function handler(req: NextApiRequest, res: NextApiResponse) {
  const startTime = Date.now();
  let project;
  try {
    if (req.method !== 'GET') {
      throw new ApiError('Method not allowed', 405);
    }

    const responseId = Number(req.query.responseId);
    const scope = (req.query.scope as string) || 'full';
    const filename = (req.query.filename as string) || 'export.csv';
    const customLimit = req.query.limit ? Number(req.query.limit) : undefined;

    if (!responseId || Number.isNaN(responseId)) {
      throw new ApiError('Missing or invalid responseId', 400);
    }

    project = await projectService.getCurrentProject();
    const deployment = await deployService.getLastDeployment(project.id);
    if (!deployment) {
      throw new ApiError(
        'No deployment found, please deploy your project first',
        400,
      );
    }

    const threadResponse = await askingService.getResponse(responseId);
    if (!threadResponse?.sql) {
      throw new ApiError('SQL not found for response', 404);
    }

    const sql = threadResponse.sql;
    const manifest = deployment.manifest;

    const limit =
      scope === 'preview'
        ? customLimit || DEFAULT_PREVIEW_LIMIT
        : customLimit || 2147483647;

    const result: any = await queryService.preview(sql, {
      project,
      manifest,
      limit,
      modelingOnly: false,
    });

    if (typeof result === 'boolean') {
      throw new ApiError('Unexpected query result format', 500);
    }

    const columns =
      result.columns?.map((c: any) => (typeof c === 'string' ? c : c.name)) ||
      [];
    const rows: any[][] = result.data || [];

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
    res.setHeader('Cache-Control', 'no-store');

    res.write('\uFEFF');

    const header = columns.map(escapeCSV).join(',') + '\r\n';
    res.write(header);

    for (const r of rows) {
      const line =
        (r || []).map((cell) => escapeCSV(formatCSVCell(cell))).join(',') +
        '\r\n';
      res.write(line);
    }

    res.end();
  } catch (error: any) {
    await handleApiError({
      error,
      res,
      projectId: project?.id,
      apiType: ApiType.RUN_SQL,
      requestPayload: req.query,
      startTime,
      logger,
    });
  }
}

export default withAuth(handler);
