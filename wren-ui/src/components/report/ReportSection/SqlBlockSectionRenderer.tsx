import { useMemo } from 'react';
import styled from 'styled-components';
import { format } from 'sql-formatter';
import { SqlBlockSectionConfig, ReportData } from '../types';

interface Props {
  config: SqlBlockSectionConfig;
  reportData: ReportData;
}

const SqlPre = styled.pre`
  background: var(--gray-2);
  border: 1px solid var(--gray-4);
  border-radius: 4px;
  padding: 12px 16px;
  font-family: 'Consolas', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--gray-9);
  margin: 0;
`;

export default function SqlBlockSectionRenderer({ config, reportData }: Props) {
  const displaySql = useMemo(() => {
    let sql = reportData.sql || '';
    if (config.formatted && sql) {
      try {
        sql = format(sql, { language: 'sql' });
      } catch {
        // keep original if formatting fails
      }
    }
    if (config.maxLines) {
      const lines = sql.split('\n');
      if (lines.length > config.maxLines) {
        sql =
          lines.slice(0, config.maxLines).join('\n') + '\n-- ... (truncated)';
      }
    }
    return sql;
  }, [reportData.sql, config.formatted, config.maxLines]);

  if (!displaySql) {
    return null;
  }

  return <SqlPre>{displaySql}</SqlPre>;
}
