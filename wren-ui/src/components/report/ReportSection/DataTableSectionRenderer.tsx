import { DataTableSectionConfig, ReportData } from '../types';
import S2DataTable from './S2DataTable';

interface Props {
  config: DataTableSectionConfig;
  reportData: ReportData;
  primaryColor?: string;
}

export default function DataTableSectionRenderer({
  config,
  reportData,
  primaryColor,
}: Props) {
  return (
    <S2DataTable
      config={config}
      reportData={reportData}
      primaryColor={primaryColor}
    />
  );
}
