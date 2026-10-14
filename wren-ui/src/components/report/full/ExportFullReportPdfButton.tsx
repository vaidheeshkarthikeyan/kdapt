// Triggers a client-side PDF render of the Full Report and downloads it.
// Mirrors the @react-pdf/renderer setup used by ExportPdfButton, but for
// the records-based, paginated full-report layout.

import { useState } from 'react';
import { pdf } from '@react-pdf/renderer';
import { Button, message } from 'antd';
import DownloadOutlined from '@ant-design/icons/DownloadOutlined';
import FullReportPdfDocument from './pdf/FullReportPdfDocument';
import type { FullReportData, GroupByConfig } from './types';

interface Props {
  data: FullReportData;
  groupByConfig: GroupByConfig;
  rowsPerPage?: number;
}

function safeFilename(s: string): string {
  return (s || 'full-report')
    .replace(/[\\\/:*?"<>|]+/g, '_')
    .replace(/\s+/g, '_')
    .slice(0, 80);
}

export default function ExportFullReportPdfButton({
  data,
  groupByConfig,
  rowsPerPage,
}: Props) {
  const [busy, setBusy] = useState(false);

  const onClick = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const blob = await pdf(
        <FullReportPdfDocument
          data={data}
          groupByConfig={groupByConfig}
          rowsPerPage={rowsPerPage}
        />,
      ).toBlob();

      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${safeFilename(data.question)}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      message.success('Full report PDF downloaded');
    } catch (err: any) {
      console.error('Full report PDF export failed:', err);
      message.error('Failed to generate PDF — see console for details');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button
      type="primary"
      size="small"
      icon={<DownloadOutlined />}
      onClick={onClick}
      loading={busy}
    >
      Export PDF
    </Button>
  );
}
