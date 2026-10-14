/**
 * Theme presets — applied via the Appearance tab in Settings.
 *
 * Each preset defines a HeaderBar gradient (the most prominent brand signal).
 * The AntD primary color and the rest of the palette are intentionally left
 * unchanged — keeping the primary static means geekblue-dependent components
 * (tree pill selection, active nav links, buttons) stay visually coherent
 * across every preset.
 *
 * To add a preset: append an entry here, give it a stable `id`, and the
 * Appearance tab picker will pick it up automatically.
 */

export type ThemePresetId = 'kdapt-teal' | 'midnight' | 'forest' | 'sunset';

export interface ThemePreset {
  id: ThemePresetId;
  label: string;
  description: string;
  /** Gradient applied to HeaderBar in light mode. */
  headerGradient: string;
  /** Gradient applied to HeaderBar in dark mode (typically the same or slightly deeper). */
  headerGradientDark: string;
  /** Chip used by the Appearance picker — first stop of the gradient. */
  swatch: string;
}

export const THEME_PRESETS: ThemePreset[] = [
  {
    id: 'kdapt-teal',
    label: 'KDAPT Teal',
    description: 'The original KDAPT brand',
    headerGradient: 'linear-gradient(90deg, #017483 0%, #025c67 100%)',
    headerGradientDark: 'linear-gradient(90deg, #014853 0%, #013840 100%)',
    swatch: '#017483',
  },
  {
    id: 'midnight',
    label: 'Midnight',
    description: 'Deep navy for low-light rooms',
    headerGradient: 'linear-gradient(90deg, #1a2a44 0%, #0d1629 100%)',
    headerGradientDark: 'linear-gradient(90deg, #101a2d 0%, #070c17 100%)',
    swatch: '#1a2a44',
  },
  {
    id: 'forest',
    label: 'Forest',
    description: 'Muted pine for a natural feel',
    headerGradient: 'linear-gradient(90deg, #1e4d3b 0%, #0f2e23 100%)',
    headerGradientDark: 'linear-gradient(90deg, #143428 0%, #081d16 100%)',
    swatch: '#1e4d3b',
  },
  {
    id: 'sunset',
    label: 'Sunset',
    description: 'Warm terracotta for impact',
    headerGradient: 'linear-gradient(90deg, #b84d20 0%, #7a2c15 100%)',
    headerGradientDark: 'linear-gradient(90deg, #8a3818 0%, #551e0e 100%)',
    swatch: '#b84d20',
  },
];

export const DEFAULT_PRESET_ID: ThemePresetId = 'kdapt-teal';

export const getPreset = (id: string | null | undefined): ThemePreset =>
  THEME_PRESETS.find((p) => p.id === id) ?? THEME_PRESETS[0];

export type ThemeMode = 'light' | 'dark' | 'system';

export const DEFAULT_MODE: ThemeMode = 'system';
