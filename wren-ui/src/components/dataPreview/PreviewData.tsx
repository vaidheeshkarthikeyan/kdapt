import { useRef, useMemo } from 'react';
import { Alert, Button, Space } from 'antd';
import { ApolloError } from '@apollo/client';
import dynamic from 'next/dynamic';
import { ColumnTitle, ColumnContext } from './previewColumns';
import { parseGraphQLError } from '@/utils/errorHandler';
import type { PivotOverride } from '@/components/pages/home/promptThread/AnswerResult';
import { withModelSetParam } from '@/utils/auth';

const DownloadOutlined = dynamic(
  () => import('@ant-design/icons').then((m) => m.DownloadOutlined),
  { ssr: false },
);

const DataPreviewTable = dynamic(
  () => import('@/components/dataPreview/DataPreviewTable'),
  { ssr: false },
);

const getPreviewColumns = (cols, { copyable }) =>
  cols.map(({ name, type }: Record<string, any>) => {
    // Debug: log column types arriving from server (remove once verified)
    console.log(`[PreviewData] column="${name}" type="${type}"`);
    return {
      dataIndex: name,
      titleText: name,
      key: name,
      ellipsis: true,
      columnType: type,
      title: <ColumnTitle name={name} type={type} />,
      render: (text) => <ColumnContext text={text} copyable={copyable} />,
      onCell: () => ({ style: { lineHeight: '24px' } }),
    };
  });

interface Props {
  previewData?: {
    data: Array<Array<any>>;
    columns: Array<{
      name: string;
      type: string;
    }>;
  };
  loading: boolean;
  error?: ApolloError;
  locale?: { emptyText: React.ReactNode };
  copyable?: boolean;
  responseId?: number;
  /** Optional: bubble up the S2 viewer's mode/pivot so the Report tab can mirror it. */
  onPivotChange?: (override: PivotOverride) => void;
}

export default function PreviewData(props: Props) {
  const {
    previewData,
    loading,
    error,
    locale,
    copyable = true,
    responseId,
    onPivotChange,
  } = props;

  const previewExportRef = useRef<(() => void) | null>(null);

  const columns = useMemo(
    () =>
      previewData?.columns &&
      getPreviewColumns(previewData.columns, { copyable }),
    [previewData?.columns, copyable],
  );

  const handleExportCSV = () => {
    previewExportRef.current?.();
  };

  const hasErrorMessage = error && error.message;
  if (!loading && hasErrorMessage) {
    const { message, shortMessage } = parseGraphQLError(error);

    return (
      <Alert
        message={shortMessage}
        description={message}
        type="error"
        showIcon
      />
    );
  }

  const exportButtons = (
    <Space size={8}>
      <Button
        size="small"
        icon={<DownloadOutlined />}
        onClick={handleExportCSV}
        disabled={!previewData?.data?.length}
      >
        Export CSV (preview)
      </Button>
      <Button
        size="small"
        icon={<DownloadOutlined />}
        onClick={() => {
          if (!responseId) return;
          const ts = new Date().toISOString().replace(/[:.]/g, '-');
          const url = `/api/v1/export_csv?responseId=${responseId}&scope=full&filename=full-data-${ts}.csv`;
          window.location.href = withModelSetParam(url);
        }}
        disabled={!responseId}
        type="default"
      >
        Export CSV (full)
      </Button>
    </Space>
  );

  return (
    <DataPreviewTable
      columns={columns}
      data={previewData?.data || []}
      loading={loading}
      locale={locale}
      copyable={copyable}
      exportRef={previewExportRef}
      responseId={responseId}
      onPivotChange={onPivotChange}
      toolbarExtra={exportButtons}
    />
  );
}
