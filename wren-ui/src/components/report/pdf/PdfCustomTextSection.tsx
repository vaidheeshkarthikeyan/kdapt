import { View, Text, StyleSheet } from '@react-pdf/renderer';
import { CustomTextSectionConfig } from '../types';

interface Props {
  config: CustomTextSectionConfig;
}

const styles = StyleSheet.create({
  text: { fontSize: 10, lineHeight: 1.6, color: '#262626', marginVertical: 4 },
});

export default function PdfCustomTextSection({ config }: Props) {
  // Strip markdown for PDF plain text
  const text = (config.markdown || '')
    .replace(/#{1,6}\s+/g, '')
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/\*(.*?)\*/g, '$1')
    .replace(/`(.*?)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1');

  return <Text style={styles.text}>{text}</Text>;
}
