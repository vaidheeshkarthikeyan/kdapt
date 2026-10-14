import { useState } from 'react';
import { Button, message, Spin } from 'antd';
import ReloadOutlined from '@ant-design/icons/ReloadOutlined';
import {
  useSavedFullReportsQuery,
  useDeleteSavedFullReportMutation,
} from '@/apollo/client/graphql/savedFullReport.generated';
import FullReportListSider from './FullReportListSider';
import SavedFullReportViewer from './SavedFullReportViewer';
import EmptyFullReports from './EmptyFullReports';

interface Props {
  initialSelectedId?: number | null;
}

export default function FullReportsPage({ initialSelectedId }: Props) {
  const [selectedId, setSelectedId] = useState<number | null>(
    initialSelectedId ?? null,
  );

  const { data, loading, refetch } = useSavedFullReportsQuery({
    fetchPolicy: 'cache-and-network',
    onCompleted: (result) => {
      if (!selectedId && result.savedFullReports.length > 0) {
        setSelectedId(
          result.savedFullReports[result.savedFullReports.length - 1].id,
        );
      }
    },
  });
  const reports = data?.savedFullReports || [];

  const [deleteSavedFullReport] = useDeleteSavedFullReportMutation({
    refetchQueries: ['SavedFullReports'],
    onCompleted: (_, query) => {
      message.success('Full Report deleted.');
      const deletedId = (query?.variables as any)?.where?.id;
      if (deletedId === selectedId) {
        const remaining = reports.filter((r) => r.id !== deletedId);
        setSelectedId(remaining.length > 0 ? remaining[0].id : null);
      }
    },
    onError: (err) => {
      console.error(err);
      message.error('Failed to delete Full Report.');
    },
  });

  const handleDelete = (id: number) => {
    deleteSavedFullReport({ variables: { where: { id } } });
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
        <span style={{ fontWeight: 600, fontSize: 16 }}>Full Reports</span>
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
      <EmptyFullReports show={reports.length === 0}>
        <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
          <FullReportListSider
            reports={reports}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onDelete={handleDelete}
          />
          {selectedReport ? (
            <SavedFullReportViewer
              key={selectedReport.id}
              savedFullReport={selectedReport}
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
              Select a Full Report from the list
            </div>
          )}
        </div>
      </EmptyFullReports>
    </div>
  );
}
