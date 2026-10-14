import { useState } from 'react';
import { Button, message, Spin } from 'antd';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import {
  useSavedReportsQuery,
  useDeleteSavedReportMutation,
  useUpdateSavedReportMutation,
} from '@/apollo/client/graphql/savedReport.generated';
import ReportListSider from './ReportListSider';
import ReportViewer from './ReportViewer';
import EmptyReports from './EmptyReports';

interface Props {
  initialSelectedId?: number | null;
}

export default function ReportsPage({ initialSelectedId }: Props) {
  const [selectedId, setSelectedId] = useState<number | null>(
    initialSelectedId ?? null,
  );

  const { data, loading, refetch } = useSavedReportsQuery({
    fetchPolicy: 'cache-and-network',
    onCompleted: (result) => {
      // Auto-select the first report if nothing is selected yet
      if (!selectedId && result.savedReports.length > 0) {
        setSelectedId(result.savedReports[result.savedReports.length - 1].id);
      }
    },
  });
  const reports = data?.savedReports || [];

  const [deleteSavedReport] = useDeleteSavedReportMutation({
    refetchQueries: ['SavedReports'],
    onCompleted: (_, query) => {
      message.success('Report deleted.');
      const deletedId = (query?.variables as any)?.where?.id;
      if (deletedId === selectedId) {
        const remaining = reports.filter((r) => r.id !== deletedId);
        setSelectedId(remaining.length > 0 ? remaining[0].id : null);
      }
    },
    onError: (err) => {
      console.error(err);
      message.error('Failed to delete report.');
    },
  });

  const [updateSavedReport] = useUpdateSavedReportMutation({
    refetchQueries: ['SavedReports'],
    onError: (err) => console.error(err),
  });

  const handleDelete = (id: number) => {
    deleteSavedReport({ variables: { where: { id } } });
  };

  const handleTemplateChange = (templateId: number) => {
    if (!selectedId) return;
    updateSavedReport({
      variables: { where: { id: selectedId }, data: { templateId } },
    });
  };

  const selectedReport = reports.find((r) => r.id === selectedId) || null;

  if (loading && reports.length === 0) {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100%',
        }}
      >
        <Spin size="large" />
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* Header */}
      <div
        className="no-print"
        style={{
          padding: '12px 16px',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          flexShrink: 0,
        }}
      >
        <span style={{ fontWeight: 600, fontSize: 16 }}>Dash Reports</span>
        <div style={{ marginLeft: 'auto' }}>
          <Button
            icon={<ReloadOutlined />}
            onClick={() => refetch()}
            loading={loading}
            size="small"
          >
            Refresh list
          </Button>
        </div>
      </div>

      {/* Body */}
      <EmptyReports show={reports.length === 0}>
        <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
          <ReportListSider
            reports={reports}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onDelete={handleDelete}
          />
          {selectedReport ? (
            <ReportViewer
              key={selectedReport.id}
              savedReport={selectedReport}
              onTemplateChange={handleTemplateChange}
            />
          ) : (
            <div
              style={{
                flex: 1,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#bfbfbf',
              }}
            >
              Select a report from the list
            </div>
          )}
        </div>
      </EmptyReports>
    </div>
  );
}
