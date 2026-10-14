import { View, Text, StyleSheet } from '@react-pdf/renderer';
import { SqlBlockSectionConfig, ReportData } from '../types';

interface Props {
  config: SqlBlockSectionConfig;
  reportData: ReportData;
}

const styles = StyleSheet.create({
  wrapper: {
    backgroundColor: '#f5f5f5',
    border: '0.5px solid #d9d9d9',
    padding: '6 8',
    borderRadius: 3,
    marginVertical: 4,
  },
  code: {
    fontFamily: 'Courier',
    fontSize: 8,
    lineHeight: 1.5,
    color: '#262626',
  },
});

export default function PdfSqlBlockSection({ config, reportData }: Props) {
  let sql = reportData.sql || '';

  if (config.formatted && sql) {
    // Simple formatting: uppercase keywords for PDF since sql-formatter is
    // a heavy import — rely on the screen renderer for formatting
    try {
      const { format } = require('sql-formatter');
      sql = format(sql, { language: 'sql' });
    } catch {
      // keep original
    }
  }

  if (config.maxLines) {
    const lines = sql.split('\n');
    if (lines.length > config.maxLines) {
      sql = lines.slice(0, config.maxLines).join('\n') + '\n-- ... (truncated)';
    }
  }

  if (!sql) return null;

  return (
    <View style={styles.wrapper}>
      <Text style={styles.code}>{sql}</Text>
    </View>
  );
}
