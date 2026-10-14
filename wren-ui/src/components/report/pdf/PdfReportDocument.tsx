import {
  Document,
  Page,
  View,
  Text,
  StyleSheet,
  Font,
} from '@react-pdf/renderer';
import {
  ReportTemplate,
  ReportData,
  ReportTheme,
  ReportSection,
} from '../types';
import PdfHeadingSection from './PdfHeadingSection';
import PdfAiAnswerSection from './PdfAiAnswerSection';
import PdfDataTableSection from './PdfDataTableSection';
import PdfChartSection from './PdfChartSection';
import PdfSqlBlockSection from './PdfSqlBlockSection';
import PdfMetricCardSection from './PdfMetricCardSection';
import PdfCustomTextSection from './PdfCustomTextSection';

interface Props {
  reportData: ReportData;
  template: ReportTemplate;
  chartSvg?: string | null;
}

const interpolateTokens = (text: string, reportData: ReportData): string =>
  text
    .replace(/\{\{question\}\}/g, reportData.question)
    .replace(/\{\{generatedAt\}\}/g, reportData.generatedAt);

const renderPdfSection = (
  section: ReportSection,
  reportData: ReportData,
  theme: ReportTheme,
  chartSvg?: string | null,
) => {
  if (!section.visible) return null;

  switch (section.type) {
    case 'HEADING':
      return (
        <PdfHeadingSection
          key={section.id}
          config={section.config as any}
          reportData={reportData}
          theme={theme}
        />
      );
    case 'AI_ANSWER':
      return (
        <PdfAiAnswerSection
          key={section.id}
          config={section.config as any}
          reportData={reportData}
        />
      );
    case 'DATA_TABLE':
      return (
        <PdfDataTableSection
          key={section.id}
          config={section.config as any}
          reportData={reportData}
          primaryColor={theme.primaryColor}
        />
      );
    case 'CHART_ECHARTS':
    case 'CHART_VISX':
      return (
        <PdfChartSection
          key={section.id}
          config={section.config as any}
          chartSvg={chartSvg}
        />
      );
    case 'SQL_BLOCK':
      return (
        <PdfSqlBlockSection
          key={section.id}
          config={section.config as any}
          reportData={reportData}
        />
      );
    case 'METRIC_CARD':
      return (
        <PdfMetricCardSection
          key={section.id}
          config={section.config as any}
          reportData={reportData}
          primaryColor={theme.primaryColor}
        />
      );
    case 'DIVIDER': {
      const divCfg = section.config as any;
      const thickness = Math.max(1, divCfg.thickness || 1);
      const dColor = divCfg.color || '#d9d9d9';
      const dStyle = divCfg.style || 'solid';
      return (
        <View
          key={section.id}
          style={{
            borderBottomWidth: thickness,
            borderBottomStyle: dStyle,
            borderBottomColor: dColor,
            marginVertical: 8,
          }}
        />
      );
    }
    case 'SPACER': {
      const h = (section.config as any).height || 16;
      return <View key={section.id} style={{ height: h }} />;
    }
    case 'CUSTOM_TEXT':
      return (
        <PdfCustomTextSection key={section.id} config={section.config as any} />
      );
    default:
      return null;
  }
};

export default function PdfReportDocument({
  reportData,
  template,
  chartSvg,
}: Props) {
  const { config } = template;
  const { theme, sections } = config;

  const pageSize = theme.pageSize as 'A4' | 'LETTER';
  const orientation = theme.orientation as 'portrait' | 'landscape';

  const sortedSections = [...sections].sort((a, b) => a.order - b.order);

  const pdfBodySizes: Record<string, number> = {
    xs: 8,
    sm: 9,
    md: 10,
    lg: 12,
    xl: 14,
    xxl: 16,
  };
  const pdfHeaderSizes: Record<string, number> = {
    xs: 7,
    sm: 8,
    md: 9,
    lg: 10,
    xl: 11,
    xxl: 12,
  };
  const pdfFontFamily = (() => {
    switch (theme.fontFamily) {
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
  })();

  const styles = StyleSheet.create({
    page: {
      padding: 36,
      fontFamily: pdfFontFamily,
      fontSize: pdfBodySizes[theme.fontSize] ?? pdfBodySizes.md,
      color: '#262626',
      backgroundColor: '#ffffff',
    },
    header: {
      backgroundColor: theme.headerBgColor,
      padding: '10 16',
      marginBottom: 16,
      borderRadius: 4,
      flexDirection: 'row',
      justifyContent: 'space-between',
      alignItems: 'flex-end',
    },
    headerText: {
      color: '#ffffff',
      fontSize: pdfHeaderSizes[theme.fontSize] ?? pdfHeaderSizes.md,
      opacity: 0.85,
    },
    footer: {
      position: 'absolute',
      bottom: 20,
      left: 36,
      right: 36,
      flexDirection: 'row',
      justifyContent: 'space-between',
    },
    footerText: { fontSize: 8, color: '#8c8c8c' },
  });

  return (
    <Document
      title={reportData.question}
      author="WrenAI"
      subject={template.name}
    >
      <Page size={pageSize} orientation={orientation} style={styles.page}>
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.headerText}>{template.name}</Text>
          {theme.showGeneratedAt && (
            <Text style={styles.headerText}>
              {new Date(reportData.generatedAt).toLocaleString()}
            </Text>
          )}
        </View>

        {/* Sections */}
        {sortedSections.map((section) =>
          renderPdfSection(section, reportData, theme, chartSvg),
        )}

        {/* Page numbers */}
        {theme.showPageNumbers && (
          <View style={styles.footer} fixed>
            <Text style={styles.footerText}>
              {reportData.question.slice(0, 60)}
            </Text>
            <Text
              style={styles.footerText}
              render={({ pageNumber, totalPages }) =>
                `${pageNumber} / ${totalPages}`
              }
            />
          </View>
        )}
      </Page>
    </Document>
  );
}
