// Composes the structured-answer block on top of the paginated records
// table. Rendered inside the Full Report tab AND fed into the PDF
// document so the screen view and the printed view stay in lockstep.

import StructuredAnswerSection from './StructuredAnswerSection';
import PaginatedRecordsTable from './PaginatedRecordsTable';
import type { FullReportData, GroupByConfig } from './types';

interface Props {
  id?: string;
  data: FullReportData;
  groupByConfig: GroupByConfig;
  rowsPerPage?: number;
}

export default function FullReportRenderer({
  id,
  data,
  groupByConfig,
  rowsPerPage,
}: Props) {
  return (
    <div id={id}>
      <StructuredAnswerSection
        answer={data.structuredAnswer}
        rowCount={data.rowCount}
        generatedAt={data.generatedAt}
      />
      <PaginatedRecordsTable
        columns={data.columns}
        rows={data.rows}
        config={groupByConfig}
        rowsPerPage={rowsPerPage}
        reportTitle={data.question || 'Records Report'}
        generatedAt={data.generatedAt}
      />
    </div>
  );
}
