// HTML rendering of the multi-page paginated records table. Shares the
// pagination engine with the PDF version so what the viewer sees on
// screen matches the PDF page-for-page.

import { useMemo } from 'react';
import styled from 'styled-components';
import type { ColumnMeta, GroupByConfig, RenderRow } from './types';
import { paginate } from './paginationEngine';

const PageBlock = styled.div`
  background: white;
  border: 1px solid var(--gray-4);
  border-radius: 4px;
  padding: 24px;
  margin-bottom: 16px;
  // page-break for browser print
  page-break-after: always;
  break-after: page;
  &:last-child {
    page-break-after: auto;
    margin-bottom: 0;
  }
`;

const PageFooter = styled.div`
  margin-top: 12px;
  text-align: right;
  font-size: 11px;
  color: var(--gray-7);
`;

const RecordsTable = styled.table`
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  th,
  td {
    padding: 6px 8px;
    border-bottom: 1px solid var(--gray-3);
    vertical-align: top;
    text-align: left;
  }
  th {
    background: var(--gray-2);
    font-weight: 600;
    color: var(--gray-8);
    border-bottom: 2px solid var(--gray-5);
    position: sticky;
    top: 0;
  }
  tr.subtotal td {
    background: var(--blue-1);
    font-weight: 600;
    border-bottom: 1px solid var(--blue-3);
  }
  tr.subtotal-l1 td {
    background: var(--blue-2);
  }
  tr.grand_total td {
    background: var(--gray-3);
    font-weight: 700;
    border-top: 2px solid var(--gray-7);
  }
  td.numeric {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
`;

const NUMERIC_TYPE_HINTS = [
  'int',
  'float',
  'double',
  'decimal',
  'numeric',
  'number',
];
function isNumericType(t: string | undefined): boolean {
  const lower = (t || '').toLowerCase();
  return NUMERIC_TYPE_HINTS.some((h) => lower.includes(h));
}

function formatCell(v: any, isNum: boolean): string {
  if (v === null || v === undefined) return '';
  if (isNum && typeof v === 'number') {
    return v.toLocaleString(undefined, {
      maximumFractionDigits: 2,
    });
  }
  if (typeof v === 'object') {
    try {
      return JSON.stringify(v);
    } catch {
      return String(v);
    }
  }
  return String(v);
}

interface Props {
  columns: ColumnMeta[];
  rows: any[][];
  config: GroupByConfig;
  rowsPerPage?: number;
  reportTitle?: string;
  generatedAt?: string;
}

export default function PaginatedRecordsTable({
  columns,
  rows,
  config,
  rowsPerPage,
  reportTitle = 'Records Report',
  generatedAt,
}: Props) {
  const pages = useMemo(
    () => paginate(rows, columns, config, { rowsPerPage }),
    [rows, columns, config, rowsPerPage],
  );

  const numericFlags = useMemo(
    () => columns.map((c) => isNumericType(c.type)),
    [columns],
  );

  if (rows.length === 0) {
    return (
      <PageBlock>
        <em>No records returned.</em>
      </PageBlock>
    );
  }

  return (
    <>
      {pages.map((p) => (
        <PageBlock key={p.pageNumber}>
          <div className="d-flex justify-between align-center mb-2">
            <strong>{reportTitle}</strong>
            <span style={{ fontSize: 11, color: 'var(--gray-7)' }}>
              {generatedAt ? new Date(generatedAt).toLocaleString() : ''}
            </span>
          </div>
          <RecordsTable>
            <thead>
              <tr>
                {columns.map((c) => (
                  <th key={c.name}>{c.name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {p.rows.map((r: RenderRow, i: number) => {
                const cls =
                  r.kind === 'subtotal'
                    ? `subtotal subtotal-l${r.breakLevel ?? 0}`
                    : r.kind === 'grand_total'
                      ? 'grand_total'
                      : '';
                return (
                  <tr key={i} className={cls}>
                    {columns.map((_c, ci) => {
                      const isNum = numericFlags[ci];
                      const val = r.values[ci];
                      // For subtotal/grand_total: show label in the
                      // first non-numeric column when no value is present.
                      const showLabel =
                        (r.kind === 'subtotal' || r.kind === 'grand_total') &&
                        ci === 0 &&
                        (val === null || val === undefined);
                      return (
                        <td key={ci} className={isNum ? 'numeric' : ''}>
                          {showLabel ? r.label : formatCell(val, isNum)}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </RecordsTable>
          <PageFooter>
            Page {p.pageNumber} of {p.totalPages}
          </PageFooter>
        </PageBlock>
      ))}
    </>
  );
}
