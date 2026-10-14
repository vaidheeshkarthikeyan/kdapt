import { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Popover, Radio, Skeleton, Space, message } from 'antd';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import PrinterOutlined from '@ant-design/icons/PrinterOutlined';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import dynamic from 'next/dynamic';

import { usePreviewDataMutation } from '@/apollo/client/graphql/home.generated';
import { useThreadResponseQuery } from '@/apollo/client/graphql/home.generated';
import type { CommonSavedReportFragment } from '@/apollo/client/graphql/savedReport.generated';
import ReportRenderer from '@/components/report/ReportRenderer';
import TemplateSelectDropdown from '@/components/report/TemplateSelectDropdown';
import type { ReportData, ReportTemplate } from '@/components/report/types';
import { useReportTemplatesQuery } from '@/apollo/client/graphql/reportTemplate.generated';

const ExportPdfButton = dynamic(
  () => import('@/components/report/ExportPdfButton'),
  { ssr: false },
);

interface Props {
  savedReport: CommonSavedReportFragment;
  onTemplateChange: (templateId: number) => void;
}

export default function ReportViewer({ savedReport, onTemplateChange }: Props) {
  const [activeTemplateId, setActiveTemplateId] = useState<number>(
    savedReport.templateId,
  );

  // Page-setup overrides (local only, not persisted)
  const [pageSize, setPageSize] = useState<'A4' | 'LETTER'>('A4');
  const [orientation, setOrientation] = useState<'portrait' | 'landscape'>(
    'portrait',
  );

  useEffect(() => {
    setActiveTemplateId(savedReport.templateId);
  }, [savedReport.id, savedReport.templateId]);

  // Fetch templates for the dropdown
  const { data: templatesData, loading: templatesLoading } =
    useReportTemplatesQuery({ fetchPolicy: 'cache-and-network' });
  const templates = (templatesData?.reportTemplates || []) as ReportTemplate[];

  const activeTemplate = useMemo(() => {
    const t = templates.find((t) => t.id === activeTemplateId);
    if (!t) return null;
    // Apply page-setup overrides without mutating the original
    return {
      ...t,
      config: {
        ...t.config,
        theme: { ...t.config.theme, pageSize, orientation },
      },
    } as ReportTemplate;
  }, [templates, activeTemplateId, pageSize, orientation]);

  // Fetch the originating thread response for answer + chart details
  const { data: responseData, loading: responseLoading } =
    useThreadResponseQuery({
      variables: { responseId: savedReport.threadResponseId },
      fetchPolicy: 'cache-and-network',
    });
  const threadResponse = responseData?.threadResponse;

  // Re-execute SQL
  const [previewData, previewDataResult] = usePreviewDataMutation({
    onError: (err) => {
      console.error(err);
      message.error('Failed to refresh report data.');
    },
  });

  useEffect(() => {
    previewData({
      variables: { where: { responseId: savedReport.threadResponseId } },
    });
  }, [savedReport.threadResponseId]);

  const handleRefresh = () => {
    previewData({
      variables: { where: { responseId: savedReport.threadResponseId } },
    });
  };

  const handlePrint = () => {
    window.print();
  };

  const reportData: ReportData | null = useMemo(() => {
    const { data, columns } = previewDataResult.data?.previewData || {};
    if (!columns || !threadResponse) return null;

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
      visxChartDetail: (threadResponse as any).newChartDetail || null,
      columns: columns.map((c) => ({ name: c.name, type: c.type })),
      rows,
      rowsAsObjects,
      generatedAt: new Date().toISOString(),
    };
  }, [previewDataResult.data, threadResponse]);

  const loading =
    previewDataResult.loading || responseLoading || templatesLoading;

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {/* Toolbar */}
      <div
        className="no-print"
        style={{
          padding: '8px 16px',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          flexWrap: 'wrap',
          flexShrink: 0,
        }}
      >
        <TemplateSelectDropdown
          templates={templates}
          value={activeTemplateId}
          onChange={(id) => {
            setActiveTemplateId(id);
          }}
          loading={templatesLoading}
        />
        <Button
          icon={<ReloadOutlined />}
          onClick={handleRefresh}
          loading={previewDataResult.loading}
          size="small"
        >
          Refresh
        </Button>

        <Popover
          trigger="click"
          title="Page setup"
          content={
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div>
                <div style={{ marginBottom: 4, fontWeight: 500, fontSize: 12 }}>
                  Page size
                </div>
                <Radio.Group
                  value={pageSize}
                  onChange={(e) => setPageSize(e.target.value)}
                  size="small"
                >
                  <Radio.Button value="A4">A4</Radio.Button>
                  <Radio.Button value="LETTER">Letter</Radio.Button>
                </Radio.Group>
              </div>
              <div>
                <div style={{ marginBottom: 4, fontWeight: 500, fontSize: 12 }}>
                  Orientation
                </div>
                <Radio.Group
                  value={orientation}
                  onChange={(e) => setOrientation(e.target.value)}
                  size="small"
                >
                  <Radio.Button value="portrait">Portrait</Radio.Button>
                  <Radio.Button value="landscape">Landscape</Radio.Button>
                </Radio.Group>
              </div>
            </div>
          }
        >
          <Button icon={<SettingOutlined />} size="small">
            Page setup
          </Button>
        </Popover>

        <div style={{ display: 'flex', gap: 8, marginLeft: 'auto' }}>
          <Button icon={<PrinterOutlined />} onClick={handlePrint} size="small">
            Print
          </Button>
          {reportData && activeTemplate && (
            <ExportPdfButton
              reportData={reportData}
              template={activeTemplate}
              rootElementId="report-viewer-renderer-root"
            />
          )}
        </div>
      </div>

      {/* Report body */}
      <div
        style={{ flex: 1, overflow: 'auto', padding: '16px 24px' }}
        id="report-viewer-body"
      >
        {!reportData && loading && (
          <Skeleton active paragraph={{ rows: 8 }} title={false} />
        )}
        {!reportData && !loading && (
          <Alert
            message="No data"
            description="Could not load report data."
            type="warning"
            showIcon
          />
        )}
        {reportData && activeTemplate && (
          <Skeleton
            active
            loading={loading}
            paragraph={{ rows: 8 }}
            title={false}
          >
            <ReportRenderer
              id="report-viewer-renderer-root"
              reportData={reportData}
              template={activeTemplate}
            />
          </Skeleton>
        )}
      </div>

      <style>{`
        @media print {
          /* The Reports page renders inside a SiderLayout (outer app
             sidebar) plus its own ReportListSider — none of which we
             want printed. Plain "display: none" on a few selectors is
             fragile because the layout chrome can change; the
             visibility-only approach is robust: hide everything, then
             un-hide the report body and lift it to fill the page. */
          @page { margin: 0.5in; }
          html, body { background: #ffffff !important; margin: 0 !important; }
          body * { visibility: hidden !important; }
          #report-viewer-body, #report-viewer-body * { visibility: visible !important; }
          #report-viewer-body {
            position: absolute !important;
            top: 0 !important;
            left: 0 !important;
            right: 0 !important;
            overflow: visible !important;
            padding: 0 !important;
          }
        }
      `}</style>
    </div>
  );
}
