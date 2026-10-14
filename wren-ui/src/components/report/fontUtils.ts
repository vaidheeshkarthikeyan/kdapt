import { ReportFontFamily, ReportFontSize } from './types';

// Map abstract font-family token → concrete CSS font stack.
export const FONT_STACKS: Record<ReportFontFamily, string> = {
  'sans-serif': '"Inter", "Segoe UI", Arial, sans-serif',
  serif: '"Georgia", "Times New Roman", serif',
  mono: '"Consolas", "Courier New", monospace',
  inter: '"Inter", "Segoe UI", Arial, sans-serif',
  roboto: '"Roboto", "Segoe UI", Arial, sans-serif',
  georgia: '"Georgia", serif',
  arial: 'Arial, "Helvetica Neue", sans-serif',
  times: '"Times New Roman", Times, serif',
  verdana: 'Verdana, Geneva, sans-serif',
  garamond: '"EB Garamond", Garamond, Georgia, serif',
};

// Body font-size in px per theme fontSize key.
export const BODY_FONT_SIZES: Record<ReportFontSize, number> = {
  xs: 11,
  sm: 13,
  md: 14,
  lg: 16,
  xl: 18,
  xxl: 22,
};

// Header bar font-size (small caption) per theme fontSize key.
export const HEADER_FONT_SIZES: Record<ReportFontSize, number> = {
  xs: 10,
  sm: 11,
  md: 12,
  lg: 14,
  xl: 16,
  xxl: 18,
};

// Heading font-size per level per theme fontSize key (px).
export const HEADING_SIZES: Record<ReportFontSize, Record<number, number>> = {
  xs: { 1: 22, 2: 17, 3: 14, 4: 12, 5: 11 },
  sm: { 1: 26, 2: 20, 3: 16, 4: 14, 5: 13 },
  md: { 1: 32, 2: 24, 3: 20, 4: 16, 5: 14 },
  lg: { 1: 40, 2: 30, 3: 24, 4: 20, 5: 16 },
  xl: { 1: 48, 2: 36, 3: 28, 4: 22, 5: 18 },
  xxl: { 1: 60, 2: 44, 3: 34, 4: 26, 5: 22 },
};

export const resolveFontStack = (
  fontFamily: ReportFontFamily | undefined,
): string =>
  FONT_STACKS[fontFamily || 'sans-serif'] || FONT_STACKS['sans-serif'];

export const resolveBodyFontSize = (
  fontSize: ReportFontSize | undefined,
): number => BODY_FONT_SIZES[fontSize || 'md'] || BODY_FONT_SIZES.md;

export const resolveHeaderFontSize = (
  fontSize: ReportFontSize | undefined,
): number => HEADER_FONT_SIZES[fontSize || 'md'] || HEADER_FONT_SIZES.md;

export const resolveHeadingSize = (
  level: number,
  fontSize: ReportFontSize | undefined,
): number => {
  const key = fontSize || 'md';
  return (
    HEADING_SIZES[key]?.[level] ??
    HEADING_SIZES.md[level] ??
    HEADING_SIZES.md[1]
  );
};

// Default per-level heading colors when the section has no explicit override.
export const DEFAULT_HEADING_COLORS = (primaryColor: string) => ({
  1: primaryColor,
  2: '#262626',
  3: '#595959',
  4: '#8c8c8c',
  5: '#8c8c8c',
});
