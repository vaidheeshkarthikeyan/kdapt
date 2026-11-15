import { withAuth } from '@server/utils/requestAuth';
import { getConfig } from '@server/config';
import { Permission, getRequestScope } from '@server/utils/requestScope';
import axios from 'axios';
import { NextApiRequest, NextApiResponse } from 'next';
import { components } from '@/common';
import { getLogger } from '@server/utils';
import { toIbisConnectionInfo } from '@server/dataSource';
import { DataSourceName } from '@server/types';

// KDAPT supply-chain demo: thin proxy from the Control Tower page to the
// internal supply-planner service. Resolves the active ModelSet (header
// x-model-set-id, same as GraphQL) and passes its Postgres connection URL
// along, so the planner never stores credentials of its own.

const logger = getLogger('API_SUPPLY_CHAIN');
const { projectService } = components;

const PLANNER =
  process.env.SUPPLY_PLANNER_ENDPOINT || 'http://supply-planner:8200';

// action -> planner path (+ request timeout; a planning run takes ~30 s).
// Reading the Control Tower needs 'view'; changing parameters or re-running
// the plan needs 'analyze'.
const ACTIONS: Record<
  string,
  { path: string; timeout: number; permission: Permission }
> = {
  dashboard: { path: '/v1/dashboard', timeout: 120_000, permission: 'view' },
  sku: { path: '/v1/sku', timeout: 60_000, permission: 'view' },
  parameters: { path: '/v1/parameters', timeout: 30_000, permission: 'view' },
  'parameters-update': {
    path: '/v1/parameters/update',
    timeout: 30_000,
    permission: 'analyze',
  },
  run: { path: '/v1/run', timeout: 300_000, permission: 'analyze' },
};

async function handler(req: NextApiRequest, res: NextApiResponse) {
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed' });
  }
  const action = ACTIONS[req.query.action as string];
  if (!action) {
    return res.status(404).json({ error: 'Unknown supply-chain action' });
  }
  if (
    getConfig().authRequired &&
    !getRequestScope()?.permissions.has(action.permission)
  ) {
    return res.status(403).json({
      error: `This action requires '${action.permission}' permission`,
    });
  }
  try {
    const header = req.headers['x-model-set-id'] as string | undefined;
    const modelSetId = header ? parseInt(header, 10) : null;
    const project = await projectService.getCurrentProject(
      Number.isNaN(modelSetId) ? null : modelSetId,
    );
    if (project.type !== DataSourceName.POSTGRES) {
      return res.status(200).json({
        ready: false,
        reason: `The Control Tower needs a PostgreSQL ModelSet (this one is ${project.type}).`,
      });
    }
    const { connectionUrl } = toIbisConnectionInfo(
      project.type,
      project.connectionInfo,
    );
    const { data } = await axios.post(
      `${PLANNER}${action.path}`,
      { ...(req.body || {}), connectionUrl },
      { timeout: action.timeout },
    );
    return res.status(200).json(data);
  } catch (err: any) {
    const status = err?.response?.status || 500;
    const detail = err?.response?.data?.detail || err?.message || 'error';
    logger.error(`supply-chain ${req.query.action} failed: ${detail}`);
    return res.status(status).json({ error: detail });
  }
}

export default withAuth(handler, { permission: 'view' });
