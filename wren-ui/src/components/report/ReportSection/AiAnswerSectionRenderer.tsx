import { Typography } from 'antd';
import MarkdownBlock from '@/components/editor/MarkdownBlock';
import { AiAnswerSectionConfig, ReportData } from '../types';

interface Props {
  config: AiAnswerSectionConfig;
  reportData: ReportData;
}

export default function AiAnswerSectionRenderer({ config, reportData }: Props) {
  let content = reportData.answerMarkdown || '';

  if (config.maxChars && content.length > config.maxChars) {
    content = content.slice(0, config.maxChars) + '…';
  }

  return (
    <div>
      {config.includeRowCount && reportData.numRowsUsedInLLM > 0 && (
        <Typography.Text
          type="secondary"
          style={{ fontSize: 12, display: 'block', marginBottom: 8 }}
        >
          Based on {reportData.numRowsUsedInLLM.toLocaleString()} data rows
        </Typography.Text>
      )}
      <MarkdownBlock content={content} />
    </div>
  );
}
