import MarkdownBlock from '@/components/editor/MarkdownBlock';
import { CustomTextSectionConfig } from '../types';

interface Props {
  config: CustomTextSectionConfig;
}

export default function CustomTextSectionRenderer({ config }: Props) {
  return <MarkdownBlock content={config.markdown || ''} />;
}
