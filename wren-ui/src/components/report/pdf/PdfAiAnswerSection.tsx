import { View, Text, StyleSheet } from '@react-pdf/renderer';
import { AiAnswerSectionConfig, ReportData } from '../types';

interface Props {
  config: AiAnswerSectionConfig;
  reportData: ReportData;
}

const styles = StyleSheet.create({
  wrapper: { marginBottom: 8 },
  rowCount: { fontSize: 8, color: '#8c8c8c', marginBottom: 4 },
  content: { fontSize: 10, lineHeight: 1.6, color: '#262626' },
});

export default function PdfAiAnswerSection({ config, reportData }: Props) {
  let content = reportData.answerMarkdown || '';
  // Strip markdown symbols for PDF plain text
  content = content
    .replace(/#{1,6}\s+/g, '')
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/\*(.*?)\*/g, '$1')
    .replace(/`(.*?)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1');

  if (config.maxChars && content.length > config.maxChars) {
    content = content.slice(0, config.maxChars) + '…';
  }

  return (
    <View style={styles.wrapper}>
      {config.includeRowCount && reportData.numRowsUsedInLLM > 0 && (
        <Text style={styles.rowCount}>
          Based on {reportData.numRowsUsedInLLM.toLocaleString()} data rows
        </Text>
      )}
      <Text style={styles.content}>{content}</Text>
    </View>
  );
}
