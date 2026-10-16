import { NextApiRequest, NextApiResponse } from 'next';
import { components } from '@/common';
import { getConfig } from '@server/config';
import { getLogger } from '@server/utils';

const logger = getLogger('API_AUTH_PROVIDERS');

// Public: sign-in methods for the login page (AUTH_PROVIDERS in kdapt-auth,
// read at runtime — changing it needs a kdapt-auth restart, not a rebuild).
export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse,
) {
  if (req.method !== 'GET') {
    return res.status(405).json({ error: 'Method not allowed' });
  }
  if (!getConfig().authRequired) {
    return res.status(200).json({ providers: [] });
  }
  try {
    const providers = await components.authService.listProviders();
    return res.status(200).json({ providers });
  } catch (err: any) {
    logger.error(`Failed to load sign-in providers: ${err.message}`);
    // Fall back to the password form so the login page stays usable.
    return res.status(200).json({
      providers: [{ id: 'local', name: 'Email and password' }],
    });
  }
}
