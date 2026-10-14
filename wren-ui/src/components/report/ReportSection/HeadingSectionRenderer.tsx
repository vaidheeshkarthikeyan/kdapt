import React from 'react';
import { HeadingSectionConfig, ReportData, ReportTheme } from '../types';
import {
  resolveFontStack,
  resolveHeadingSize,
  DEFAULT_HEADING_COLORS,
} from '../fontUtils';

interface Props {
  config: HeadingSectionConfig;
  reportData: ReportData;
  theme?: ReportTheme;
}

const interpolateTokens = (text: string, reportData: ReportData): string => {
  return text
    .replace(/\{\{question\}\}/g, reportData.question)
    .replace(/\{\{generatedAt\}\}/g, reportData.generatedAt);
};

export default function HeadingSectionRenderer({
  config,
  reportData,
  theme,
}: Props) {
  const text = interpolateTokens(config.text, reportData);
  const level = (config.level as 1 | 2 | 3 | 4 | 5) || 1;
  const fontSize = resolveHeadingSize(level, theme?.fontSize);

  // Per-heading override → else level default → else theme primary color.
  const defaults = DEFAULT_HEADING_COLORS(theme?.primaryColor || '#1890ff');
  const color = config.color || defaults[level] || defaults[1];

  // Per-heading font-family override falls back to theme font.
  const fontFamily = resolveFontStack(config.fontFamily || theme?.fontFamily);

  const bold = config.bold ?? level <= 2;
  const italic = !!config.italic;

  return React.createElement(
    `h${level}`,
    {
      style: {
        marginTop: 0,
        marginBottom: '0.4em',
        fontSize,
        fontFamily,
        fontWeight: bold ? 700 : 500,
        fontStyle: italic ? 'italic' : 'normal',
        lineHeight: 1.25,
        color,
      },
    },
    text,
  );
}
