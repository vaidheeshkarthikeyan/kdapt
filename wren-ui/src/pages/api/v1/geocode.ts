import { withAuth } from '@server/utils/requestAuth';
import { NextApiRequest, NextApiResponse } from 'next';

type GeocodePoint = { lat: number; lng: number };
type GeocodeMetadata = {
  countryCode?: string;
  countryName?: string;
};

type GeocodeRequestBody = {
  cities?: string[];
  countryBiasCodes?: string[];
};

const CACHE_TTL_MS = 1000 * 60 * 60 * 24;
const geocodeCache = new Map<
  string,
  {
    point: GeocodePoint;
    metadata: GeocodeMetadata;
    expiresAt: number;
  }
>();

const normalizeCity = (value: string) => value.trim().toLowerCase();
const COUNTRY_CODE_REGEX = /^[a-z]{2}$/;

const parseCountryCodes = (codes?: string[]) =>
  Array.from(
    new Set(
      (codes || [])
        .map((code) =>
          String(code || '')
            .trim()
            .toLowerCase(),
        )
        .filter((code) => COUNTRY_CODE_REGEX.test(code)),
    ),
  );

const defaultCountryBiasCodes = parseCountryCodes(
  String(process.env.SMART_CHARTS_GEOCODE_COUNTRY_BIAS || '')
    .split(',')
    .filter(Boolean),
);

const getCacheKey = (city: string, countryBiasCodes: string[]) => {
  const biasKey = countryBiasCodes.length
    ? countryBiasCodes.slice().sort().join(',')
    : 'global';
  return `${normalizeCity(city)}|${biasKey}`;
};

const getCachedPoint = (city: string, countryBiasCodes: string[]) => {
  const key = getCacheKey(city, countryBiasCodes);
  const cached = geocodeCache.get(key);
  if (!cached) return null;
  if (cached.expiresAt < Date.now()) {
    geocodeCache.delete(key);
    return null;
  }
  return cached;
};

const setCachedPoint = (
  city: string,
  countryBiasCodes: string[],
  point: GeocodePoint,
  metadata: GeocodeMetadata,
) => {
  geocodeCache.set(getCacheKey(city, countryBiasCodes), {
    point,
    metadata,
    expiresAt: Date.now() + CACHE_TTL_MS,
  });
};

const geocodeCity = async (
  city: string,
  countryBiasCodes: string[],
): Promise<{ point: GeocodePoint; metadata: GeocodeMetadata } | null> => {
  const cached = getCachedPoint(city, countryBiasCodes);
  if (cached) return cached;

  const query = encodeURIComponent(city);
  const countryCodes = countryBiasCodes.join(',');
  const countryFilter = countryCodes
    ? `&countrycodes=${encodeURIComponent(countryCodes)}`
    : '';
  const response = await fetch(
    `https://nominatim.openstreetmap.org/search?q=${query}&format=json&limit=1&addressdetails=1${countryFilter}`,
    {
      headers: {
        'User-Agent': 'wren-ui-smartcharts/1.0',
        Accept: 'application/json',
      },
    },
  );

  if (!response.ok) {
    return null;
  }

  const payload = (await response.json()) as Array<{
    lat: string;
    lon: string;
    address?: {
      country_code?: string;
      country?: string;
    };
  }>;
  const first = payload?.[0];
  if (!first) return null;

  const lat = Number(first.lat);
  const lng = Number(first.lon);
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;

  const point = { lat, lng };
  const metadata: GeocodeMetadata = {
    countryCode:
      String(first.address?.country_code || '').toUpperCase() || undefined,
    countryName: String(first.address?.country || '').trim() || undefined,
  };
  setCachedPoint(city, countryBiasCodes, point, metadata);
  return { point, metadata };
};

async function handler(req: NextApiRequest, res: NextApiResponse) {
  if (req.method !== 'POST') {
    res.status(405).json({ error: 'Method Not Allowed' });
    return;
  }

  const { cities = [], countryBiasCodes } = (req.body ||
    {}) as GeocodeRequestBody;
  if (!Array.isArray(cities)) {
    res.status(400).json({ error: 'cities must be an array' });
    return;
  }

  if (countryBiasCodes !== undefined && !Array.isArray(countryBiasCodes)) {
    res.status(400).json({ error: 'countryBiasCodes must be an array' });
    return;
  }

  const resolvedCountryBiasCodes = parseCountryCodes(
    countryBiasCodes && countryBiasCodes.length
      ? countryBiasCodes
      : defaultCountryBiasCodes,
  );

  const uniqueCities = Array.from(
    new Set(cities.map((city) => String(city || '').trim()).filter(Boolean)),
  ).slice(0, 150);

  const locations: Record<string, GeocodePoint> = {};
  const countries: Record<string, GeocodeMetadata> = {};

  for (const city of uniqueCities) {
    try {
      const result = await geocodeCity(city, resolvedCountryBiasCodes);
      if (result) {
        locations[city] = result.point;
        countries[city] = result.metadata;
      }
    } catch {
      // Skip failed city lookup and continue with remaining cities.
    }
  }

  res.status(200).json({
    locations,
    countries,
    countryBiasCodes: resolvedCountryBiasCodes,
  });
}

export default withAuth(handler);
