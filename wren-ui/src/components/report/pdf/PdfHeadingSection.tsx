import { Text, StyleSheet } from '@react-pdf/renderer';
import { HeadingSectionConfig, ReportData, ReportTheme } from '../types';
import { resolveHeadingSize, DEFAULT_HEADING_COLORS } from '../fontUtils';

interface Props {
  config: HeadingSectionConfig;
  reportData: ReportData;
  theme: ReportTheme;
}

// react-pdf only ships Helvetica / Times / Courier by default. Map the
// expanded font-family tokens to one of the three built-ins so the PDF
// still differentiates sans/serif/mono regardless of the theme font.
const toPdfFont = (family?: string): string => {
  switch (family) {
    case 'mono':
      return 'Courier';
    case 'serif':
    case 'georgia':
    case 'times':
    case 'garamond':
      return 'Times-Roman';
    default:
      return 'Helvetica';
  }
};

export default function PdfHeadingSection({
  config,
  reportData,
  theme,
}: Props) {
  const text = (config.text || '')
    .replace(/\{\{question\}\}/g, reportData.question)
    .replace(/\{\{generatedAt\}\}/g, reportData.generatedAt);

  // Scale the UI px size into PDF points (roughly 1pt ≈ 1.33px).
  const uiSize = resolveHeadingSize(config.level, theme.fontSize);
  const pdfSize = Math.round(uiSize * 0.6);

  const defaults = DEFAULT_HEADING_COLORS(theme.primaryColor);
  const color = config.color || defaults[config.level] || defaults[1];
  const fontFamily = toPdfFont(config.fontFamily || theme.fontFamily);
  const bold = config.bold ?? config.level <= 2;

  const style = StyleSheet.create({
    heading: {
      fontSize: pdfSize,
      fontFamily,
      color,
      fontWeight: bold ? 'bold' : 'normal',
      marginBottom: 6,
      marginTop: 8,
    },
  }).heading;

  return <Text style={style}>{text}</Text>;
}
