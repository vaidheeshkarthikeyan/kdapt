import { useThreadAccess } from '@/components/pages/home/promptThread/store';
import { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Skeleton, Space } from 'antd';
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import { useRouter } from 'next/router';
import { Path } from '@/utils/enum';
import {
  Props as AnswerResultProps,
  ChartOverride,
  PivotOverride,
} from '@/components/pages/home/promptThread/AnswerResult';
import {
  useCountRecordsMutation,
  usePreviewDataMutation,
} from '@/apollo/client/graphql/home.generated';
import { useReportTemplatesQuery } from '@/apollo/client/graphql/reportTemplate.generated';
import ElapsedStatus from '@/components/report/ElapsedStatus';
import ReportRenderer from '@/components/report/ReportRenderer';
import TemplateSelectDropdown from '@/components/report/TemplateSelectDropdown';
import type { ReportTemplate, ReportData } from '@/components/report/types';
import SaveReportModal from '@/components/pages/home/reports/SaveReportModal';

import dynamic from 'next/dynamic';
const ExportPdfButton = dynamic(
  () => import('@/components/report/ExportPdfButton'),
  { ssr: false },
);

interface ReportAnswerProps extends AnswerResultProps {
  /**
   * Live chart picks from the sibling Charts tab. When present, every
   * CHART_VISX section in the rendered template is patched in-memory with
   * these values, so swapping chart type / X / Y / aggregation / series in
   * the Charts tab is immediately reflected in the Report tab. The saved
   * template is never mutated — only the renderer's input.
   */
  chartOverride?: ChartOverride | null;
  /**
   * Live data-preview pivot picks from the Answer tab. When present, every
   * DATA_TABLE section in the rendered template is patched with the same
   * mode (flat/pivot) and pivot config, so the report mirrors what the
   * viewer set up in the data preview.
   */
  pivotOverride?: PivotOverride | null;
}

export default function ReportAnswer({
  threadResponse,
  chartOverride,
  pivotOverride,
}: ReportAnswerProps) {
  const router = useRouter();
  const [selectedTemplateId, setSelectedTemplateId] = useState<number | null>(
    null,
  );
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const { canAnalyze } = useThreadAccess();
  const reportsEnabled = process.env.NEXT_PUBLIC_REPORTS_TAB_ENABLED === 'true';

  const { data: templatesData, loading: templatesLoading } =
    useReportTemplatesQuery({ fetchPolicy: 'cache-and-network' });

  const templates = (templatesData?.reportTemplates || []) as ReportTemplate[];

  useEffect(() => {
    if (!selectedTemplateId && templates.length > 0) {
      setSelectedTemplateId(templates[0].id);
    }
  }, [templates, selectedTemplateId]);

  const selectedTemplate = useMemo(
    () => templates.find((t) => t.id === selectedTemplateId) || null,
    [templates, selectedTemplateId],
  );

  // Apply the user's runtime chart picks (from the Charts tab) and pivot
  // picks (from the data preview) onto every CHART_VISX / DATA_TABLE
  // section without touching the saved template.
  const renderTemplate = useMemo<ReportTemplate | null>(() => {
    if (!selectedTemplate) return null;
    if (!chartOverride && !pivotOverride) return selectedTemplate;
    const next: ReportTemplate = JSON.parse(JSON.stringify(selectedTemplate));
    for (const section of next.config?.sections ?? []) {
      if (section.type === 'CHART_VISX' && chartOverride) {
        const cfg: any = section.config || {};
        section.config = {
          ...cfg,
          defaultStyle: chartOverride.style ?? cfg.defaultStyle,
          xAxis: chartOverride.xAxis ?? cfg.xAxis,
          yAxis: chartOverride.yAxis ?? cfg.yAxis,
          aggregation: chartOverride.aggregation ?? cfg.aggregation,
          seriesField: chartOverride.seriesField ?? cfg.seriesField,
          color: chartOverride.color ?? cfg.color,
        };
      } else if (section.type === 'DATA_TABLE' && pivotOverride) {
        const cfg: any = section.config || {};
        section.config = {
          ...cfg,
          mode: pivotOverride.mode ?? cfg.mode,
          // null from override means "viewer cleared their runtime pivot" —
          // fall back to whatever the template authored.
          pivot: pivotOverride.pivot ?? cfg.pivot,
        };
      }
    }
    return next;
  }, [selectedTemplate, chartOverride, pivotOverride]);

  const [previewData, previewDataResult] = usePreviewDataMutation({
    onError: (err) => console.error(err),
  });

  // Pre-flight COUNT(*) so the loading status can show a real bound +
  // animated progress bar. Fired in parallel with the preview itself so
  // the count usually lands first and the bar starts moving immediately.
  const [countRecords, countRecordsResult] = useCountRecordsMutation({
    onError: (err) => console.error(err),
  });
  const progressTargetRaw: number | null =
    (countRecordsResult.data?.countRecords as any)?.count ?? null;
  // Dash Reports cap fetches at 500 rows; clamp the progress target so
  // the bar reflects what the user will actually see.
  const progressTarget =
    progressTargetRaw == null ? null : Math.min(progressTargetRaw, 500);

  useEffect(() => {
    previewData({ variables: { where: { responseId: threadResponse.id } } });
    countRecords({ variables: { responseId: threadResponse.id } });
  }, [previewData, countRecords, threadResponse.id]);

  const reportData: ReportData | null = useMemo(() => {
    const { data, columns } = previewDataResult.data?.previewData || {};
    if (!columns) return null;

    const rows = data || [];
    const rowsAsObjects = rows.map((row) =>
      columns.reduce(
        (acc, col, i) => {
          acc[col.name] = row[i];
          return acc;
        },
        {} as Record<string, any>,
      ),
    );

    return {
      question: threadResponse.question || '',
      sql: threadResponse.sql || '',
      answerMarkdown: threadResponse.answerDetail?.content || '',
      numRowsUsedInLLM: threadResponse.answerDetail?.numRowsUsedInLLM || 0,
      echartsOption: (threadResponse.chartDetail?.chartSchema as any) || null,
      visxChartDetail: threadResponse.newChartDetail || null,
      columns: columns.map((c) => ({ name: c.name, type: c.type })),
      rows,
      rowsAsObjects,
      generatedAt: new Date().toISOString(),
    };
  }, [previewDataResult.data, threadResponse]);

  const loading = previewDataResult.loading || templatesLoading;
  // Dash Reports run against the standard 500-row preview path (the
  // "older report section"). Surface that bound to the viewer so the
  // status line is meaningful while the fetch is in flight.
  const previewRowCount =
    previewDataResult.data?.previewData?.data?.length ?? null;

  if (!reportData && loading) {
    return (
      <div className="p-6">
        <Skeleton active paragraph={{ rows: 6 }} title={false} />
        <ElapsedStatus
          running
          label="Fetching records…"
          maxRows={progressTarget == null ? 500 : undefined}
          progressTarget={progressTarget}
          actualRows={previewRowCount}
        />
      </div>
    );
  }

  if (!reportData) {
    return (
      <div className="p-6">
        <Alert
          message="No data available"
          description="Run a query with results to generate a report."
          type="info"
          showIcon
        />
      </div>
    );
  }

  return (
    <div className="p-6">
      {/* Toolbar */}
      <Space
        wrap
        className="mb-4"
        style={{ width: '100%', justifyContent: 'space-between' }}
      >
        <TemplateSelectDropdown
          templates={templates}
          value={selectedTemplateId}
          onChange={setSelectedTemplateId}
          loading={templatesLoading}
        />
        {renderTemplate && (
          <ExportPdfButton reportData={reportData} template={renderTemplate} />
        )}
        {reportsEnabled && canAnalyze && (
          <Button
            icon={<SaveOutlined />}
            size="small"
            onClick={() => setSaveModalOpen(true)}
          >
            Save to Reports
          </Button>
        )}
      </Space>

      {/* Report */}
      {renderTemplate ? (
        <Skeleton
          active
          loading={loading}
          paragraph={{ rows: 6 }}
          title={false}
        >
          <ReportRenderer
            id="report-renderer-root"
            reportData={reportData}
            template={renderTemplate}
          />
        </Skeleton>
      ) : (
        <Alert
          message="No template selected"
          description="Select a report template from the dropdown above, or create one in Settings → Report templates."
          type="info"
          showIcon
        />
      )}
      {reportsEnabled && (
        <SaveReportModal
          open={saveModalOpen}
          threadResponseId={threadResponse.id}
          initialTemplateId={selectedTemplateId}
          onClose={() => setSaveModalOpen(false)}
          onSaved={(savedReportId) => {
            setSaveModalOpen(false);
            router.push(`${Path.HomeReports}?id=${savedReportId}`);
          }}
        />
      )}
    </div>
  );
}
