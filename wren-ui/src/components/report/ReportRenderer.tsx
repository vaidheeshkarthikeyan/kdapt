import { Typography } from 'antd';
import styled from 'styled-components';
import { ReportTemplate, ReportData, ReportTheme } from './types';
import type { ReportSection } from './types';
import {
  resolveFontStack,
  resolveBodyFontSize,
  resolveHeaderFontSize,
} from './fontUtils';
import HeadingSectionRenderer from './ReportSection/HeadingSectionRenderer';
import AiAnswerSectionRenderer from './ReportSection/AiAnswerSectionRenderer';
import DataTableSectionRenderer from './ReportSection/DataTableSectionRenderer';
import ChartEChartsSectionRenderer from './ReportSection/ChartEChartsSectionRenderer';
import ChartVisxSectionRenderer from './ReportSection/ChartVisxSectionRenderer';
import SqlBlockSectionRenderer from './ReportSection/SqlBlockSectionRenderer';
import MetricCardSectionRenderer from './ReportSection/MetricCardSectionRenderer';
import DividerSectionRenderer from './ReportSection/DividerSectionRenderer';
import CustomTextSectionRenderer from './ReportSection/CustomTextSectionRenderer';

interface Props {
  reportData: ReportData;
  template: ReportTemplate;
  id?: string;
}

const ReportWrapper = styled.div<{ $theme: ReportTheme }>`
  font-family: ${(p) => resolveFontStack(p.$theme.fontFamily)};
  font-size: ${(p) => resolveBodyFontSize(p.$theme.fontSize)}px;
  background: #fff;
  color: var(--gray-9);
  padding: 0;
`;

const ReportHeader = styled.div<{ $bgColor: string }>`
  background: ${(p) => p.$bgColor};
  color: white;
  padding: 20px 28px;
  border-radius: 4px 4px 0 0;
  margin-bottom: 24px;
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
`;

const ReportBody = styled.div`
  padding: 0 4px;
`;

const SectionWrapper = styled.div`
  margin-bottom: 24px;
`;

const renderSection = (
  section: ReportSection,
  reportData: ReportData,
  theme: ReportTheme,
) => {
  if (!section.visible) return null;

  switch (section.type) {
    case 'HEADING':
      return (
        <HeadingSectionRenderer
          config={section.config as any}
          reportData={reportData}
          theme={theme}
        />
      );
    case 'AI_ANSWER':
      return (
        <AiAnswerSectionRenderer
          config={section.config as any}
          reportData={reportData}
        />
      );
    case 'DATA_TABLE':
      return (
        <DataTableSectionRenderer
          config={section.config as any}
          reportData={reportData}
          primaryColor={theme.primaryColor}
        />
      );
    case 'CHART_ECHARTS':
      return (
        <ChartEChartsSectionRenderer
          config={section.config as any}
          reportData={reportData}
        />
      );
    case 'CHART_VISX':
      return (
        <ChartVisxSectionRenderer
          config={section.config as any}
          reportData={reportData}
        />
      );
    case 'SQL_BLOCK':
      return (
        <SqlBlockSectionRenderer
          config={section.config as any}
          reportData={reportData}
        />
      );
    case 'METRIC_CARD':
      return (
        <MetricCardSectionRenderer
          config={section.config as any}
          reportData={reportData}
          primaryColor={theme.primaryColor}
        />
      );
    case 'DIVIDER':
      return <DividerSectionRenderer config={section.config as any} />;
    case 'SPACER': {
      const spacerConfig = section.config as any;
      return <div style={{ height: spacerConfig.height || 16 }} />;
    }
    case 'CUSTOM_TEXT':
      return <CustomTextSectionRenderer config={section.config as any} />;
    default:
      return null;
  }
};

export default function ReportRenderer({ reportData, template, id }: Props) {
  const { config } = template;
  const { theme, sections } = config;

  const sortedSections = [...sections].sort((a, b) => a.order - b.order);

  return (
    <ReportWrapper $theme={theme} id={id}>
      <ReportHeader $bgColor={theme.headerBgColor}>
        <div>
          <Typography.Text
            style={{
              color: 'rgba(255,255,255,0.85)',
              fontSize: resolveHeaderFontSize(theme.fontSize),
              fontFamily: resolveFontStack(theme.fontFamily),
            }}
          >
            {template.name}
          </Typography.Text>
        </div>
        {theme.showGeneratedAt && (
          <Typography.Text
            style={{
              color: 'rgba(255,255,255,0.7)',
              fontSize: resolveHeaderFontSize(theme.fontSize),
              fontFamily: resolveFontStack(theme.fontFamily),
            }}
          >
            {new Date(reportData.generatedAt).toLocaleString()}
          </Typography.Text>
        )}
      </ReportHeader>
      <ReportBody>
        {sortedSections.map((section) => {
          const rendered = renderSection(section, reportData, theme);
          if (!rendered) return null;
          return <SectionWrapper key={section.id}>{rendered}</SectionWrapper>;
        })}
      </ReportBody>
    </ReportWrapper>
  );
}
