// DataPreviewTable.tsx
// Replacement for UniverSheetContent. Renders preview query results through
// the AntV S2 sheet via our existing S2DataTable component, and wires up the
// CSV export ref that PreviewData.tsx uses.
//
// Loaded with { ssr: false } via dynamic() from PreviewData.tsx — browser-only.

import { useEffect, useMemo, type MutableRefObject } from 'react';
import { Empty, Spin } from 'antd';
import styled from 'styled-components';
import S2DataTable from '@/components/report/ReportSection/S2DataTable';
import type {
  DataTableSectionConfig,
  ReportData,
} from '@/components/report/types';
import type { PivotOverride } from '@/components/pages/home/promptThread/AnswerResult';

// Preview payload shape comes straight from the previewData GraphQL mutation:
//   { columns: [{name, type}], data: any[][] }
// which differs from the report side (rowsAsObjects). We adapt here so every
// caller converges on the same S2 rendering path.

export interface PreviewColumnConfig {
  dataIndex: string;
  titleText: string;
  key: string;
  columnType?: string;
  [extraAntdTableProp: string]: unknown;
}

interface Props {
  columns: PreviewColumnConfig[] | undefined;
  data: Array<any[]>;
  loading: boolean;
  locale?: { emptyText?: React.ReactNode };
  copyable?: boolean;
  exportRef?: MutableRefObject<(() => void) | null>;
  height?: number;
  /**
   * Thread-response id. When set, S2DataTable will request an AI-suggested
   * pivot layout the first time the user flips to Pivot mode.
   */
  responseId?: number;
  /**
   * Bubble up the S2 viewer's mode/pivot so callers (e.g. the Answer tab)
   * can mirror it into other surfaces (the Report tab).
   */
  onPivotChange?: (override: PivotOverride) => void;
  /** Node rendered right-aligned on the S2 toolbar row (e.g. export buttons). */
  toolbarExtra?: React.ReactNode;
}

// ── Numeric type detection (kept in sync with UniverSheetContent behaviour) ──
const NUMERIC_TYPES = new Set([
  'TINYINT',
  'INT2',
  'SMALLINT',
  'INT4',
  'INTEGER',
  'INT',
  'INT8',
  'INT64',
  'BIGINT',
  'NUMERIC',
  'DECIMAL',
  'FLOAT',
  'FLOAT4',
  'REAL',
  'FLOAT8',
  'DOUBLE',
  'NUMBER',
  'INT16',
  'INT32',
  'UINT8',
  'UINT16',
  'UINT32',
  'UINT64',
  'FLOAT16',
  'FLOAT32',
  'FLOAT64',
]);

const normalizeType = (t: string | undefined) =>
  (t || '').toUpperCase().trim().split('(')[0].split('[')[0].trim();

const isNumericType = (t?: string) => NUMERIC_TYPES.has(normalizeType(t));

// ── CSV helpers ───────────────────────────────────────────────────────────────
const csvEscape = (v: unknown): string => {
  const s = v === null || v === undefined ? '' : String(v);
  return s.includes(',') || s.includes('"') || s.includes('\n')
    ? `"${s.replace(/"/g, '""')}"`
    : s;
};

const buildCsv = (headers: string[], rows: Array<Array<unknown>>): string =>
  [
    headers.map(csvEscape).join(','),
    ...rows.map((r) => r.map(csvEscape).join(',')),
  ].join('\n');

const triggerCsvDownload = (csv: string) => {
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `preview-data-${new Date().toISOString().replace(/[:.]/g, '-')}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
};

// ── Styled shell ──────────────────────────────────────────────────────────────
const Wrapper = styled.div`
  width: 100%;
`;

const LoadingShell = styled.div`
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 240px;
`;

export default function DataPreviewTable({
  columns,
  data,
  loading,
  locale,
  exportRef,
  height = 420,
  responseId,
  onPivotChange,
  toolbarExtra,
}: Props) {
  // 1. Turn 2D rows into object rows keyed by dataIndex / name.
  const rowsAsObjects = useMemo(() => {
    if (!columns || !data) return [];
    return data.map((row) => {
      const obj: Record<string, unknown> = {};
      columns.forEach((col, idx) => {
        obj[col.dataIndex] = row[idx];
      });
      return obj;
    });
  }, [columns, data]);

  // 2. Build the ReportData shape S2DataTable expects.
  const reportData: ReportData = useMemo(
    () => ({
      question: '',
      sql: '',
      answerMarkdown: '',
      numRowsUsedInLLM: rowsAsObjects.length,
      echartsOption: null,
      visxChartDetail: null,
      columns: (columns ?? []).map((c) => ({
        name: c.dataIndex,
        type: c.columnType,
      })),
      rows: data,
      rowsAsObjects,
      generatedAt: new Date().toISOString(),
    }),
    [columns, data, rowsAsObjects],
  );

  // 3. Auto-build column overrides so numeric columns align right and carry
  //    their author label from the original preview column config.
  const columnOverrides = useMemo(() => {
    const out: NonNullable<DataTableSectionConfig['columnOverrides']> = {};
    (columns ?? []).forEach((col) => {
      const override: Record<string, unknown> = {};
      if (col.titleText && col.titleText !== col.dataIndex) {
        override.label = col.titleText;
      }
      if (isNumericType(col.columnType)) {
        override.align = 'right';
      }
      if (Object.keys(override).length) {
        out[col.dataIndex] = override;
      }
    });
    return out;
  }, [columns]);

  const config: DataTableSectionConfig = useMemo(
    () => ({
      maxRows: rowsAsObjects.length || 500,
      showColumnTypes: false,
      striped: true,
      mode: 'flat',
      enableSort: true,
      enableFilter: true,
      enableResize: true,
      frozenRowHeader: true,
      height,
      columnOverrides,
    }),
    [rowsAsObjects.length, columnOverrides, height],
  );

  // 4. Wire the CSV export ref so the "Export CSV (preview)" button in
  //    PreviewData.tsx keeps working.
  useEffect(() => {
    if (!exportRef) return;
    exportRef.current = () => {
      const headers = (columns ?? []).map((c) => c.titleText || c.dataIndex);
      const rows = rowsAsObjects.map((obj) =>
        (columns ?? []).map((c) => obj[c.dataIndex]),
      );
      triggerCsvDownload(buildCsv(headers, rows));
    };
    return () => {
      if (exportRef.current) exportRef.current = null;
    };
  }, [exportRef, columns, rowsAsObjects]);

  if (loading) {
    return (
      <LoadingShell>
        <Spin />
      </LoadingShell>
    );
  }

  if (!columns || !columns.length || rowsAsObjects.length === 0) {
    return (
      <Empty
        description={locale?.emptyText ?? 'No data'}
        style={{ padding: '40px 0' }}
      />
    );
  }

  return (
    <Wrapper>
      <S2DataTable
        config={config}
        reportData={reportData}
        responseId={responseId}
        onPivotChange={onPivotChange}
        toolbarExtra={toolbarExtra}
      />
    </Wrapper>
  );
}
