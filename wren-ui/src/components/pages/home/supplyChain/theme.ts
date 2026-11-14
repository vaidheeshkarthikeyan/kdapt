import { theme } from 'antd';
import type { PlanStatus } from './api';

// Colour roles for the Control Tower. Categorical slots follow the validated
// reference order (light and dark steps each validated against their own
// surface) and are assigned by meaning, consistently across every chart:
// actuals = slot 1, forecast = slot 2, projected stock = slot 3, inbound =
// slot 4. Status colours are reserved for plan state and always ship with an
// icon + text label.

export interface Palette {
  series: { actual: string; forecast: string; stock: string; inbound: string };
  pipeline: { inTransit: string; onOrder: string }; // ordinal: one hue, two steps
  ink: {
    primary: string;
    secondary: string;
    muted: string;
    grid: string;
    surface: string;
    tooltip: string;
  };
}

const LIGHT: Palette = {
  series: {
    actual: '#2a78d6',
    forecast: '#eb6834',
    stock: '#1baf7a',
    inbound: '#eda100',
  },
  pipeline: { inTransit: '#2a78d6', onOrder: '#86b6ef' },
  ink: {
    primary: '#0b0b0b',
    secondary: '#52514e',
    muted: '#898781',
    grid: '#e6e5e1',
    surface: '#fcfcfb',
    tooltip: '#ffffff',
  },
};

// The Control Tower is pinned to the light theme (see LIGHT_PAGE_THEME): the
// host app's dark mode is incomplete (cards, tables and canvases stay light),
// so a dark chart palette would sit on light surfaces and lose contrast.
export const PALETTE = LIGHT;

// Page-level antd theme: default (light) algorithm regardless of the app mode.
export const LIGHT_PAGE_THEME = { algorithm: theme.defaultAlgorithm };

// Status colours (fixed; always paired with an icon + label).
export const STATUS = {
  good: '#0ca30c',
  warning: '#fab219',
  serious: '#ec835a',
  critical: '#d03b3b',
};

const NEUTRAL = '#898781';

export const PLAN_STATUS_COLOR: Record<PlanStatus, string> = {
  Critical: STATUS.critical,
  'At Risk': STATUS.serious,
  'Order Now': STATUS.warning,
  Healthy: STATUS.good,
  Excess: NEUTRAL,
  Discontinued: NEUTRAL,
};

export const SEVERITY_COLOR: Record<string, string> = {
  High: STATUS.critical,
  Medium: STATUS.serious,
  Low: NEUTRAL,
};

export const URGENCY_COLOR: Record<string, string> = {
  Expedite: STATUS.critical,
  'Order this week': STATUS.serious,
  'Order within 2 weeks': STATUS.warning,
  Planned: NEUTRAL,
};

export const usd = (v: number | null | undefined, compact = false) => {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  if (compact && Math.abs(v) >= 1000) {
    const units: [number, string][] = [
      [1e6, 'm'],
      [1e3, 'k'],
    ];
    for (const [div, suffix] of units) {
      if (Math.abs(v) >= div)
        return `$${(v / div).toFixed(div === 1e6 ? 2 : 0)}${suffix}`;
    }
  }
  return `$${Math.round(v).toLocaleString('en-US')}`;
};

export const num = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined || Number.isNaN(v)
    ? '—'
    : Number(v).toLocaleString('en-US', {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      });

export const shortDate = (iso: string | null | undefined) =>
  iso
    ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString('en-US', {
        day: '2-digit',
        month: 'short',
      })
    : '—';

export const weekLabel = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString('en-US', {
    day: '2-digit',
    month: 'short',
  });
