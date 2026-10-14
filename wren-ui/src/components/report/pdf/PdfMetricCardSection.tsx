import { View, Text, StyleSheet } from '@react-pdf/renderer';
import { MetricCardSectionConfig, ReportData } from '../types';

interface Props {
  config: MetricCardSectionConfig;
  reportData: ReportData;
  primaryColor: string;
}

const formatValue = (
  raw: any,
  format?: 'number' | 'currency' | 'percent',
  prefix?: string,
  suffix?: string,
): string => {
  if (raw === null || raw === undefined) return '–';
  const num = Number(raw);
  let formatted: string;
  if (!isNaN(num)) {
    if (format === 'currency') {
      formatted = new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: 'USD',
        maximumFractionDigits: 0,
      }).format(num);
    } else if (format === 'percent') {
      formatted = `${(num * 100).toFixed(1)}%`;
    } else {
      formatted = new Intl.NumberFormat().format(num);
    }
  } else {
    formatted = String(raw);
  }
  return `${prefix || ''}${formatted}${suffix || ''}`;
};

export default function PdfMetricCardSection({
  config,
  reportData,
  primaryColor,
}: Props) {
  const row = reportData.rowsAsObjects[config.rowIndex ?? 0];
  const col =
    config.valueColumn ||
    reportData.columns.find((c) => {
      const v = row?.[c.name];
      return v !== null && v !== undefined && !isNaN(Number(v));
    })?.name;

  const rawValue = row && col ? row[col] : null;
  const displayValue = formatValue(
    rawValue,
    config.format,
    config.prefix,
    config.suffix,
  );

  const styles = StyleSheet.create({
    card: {
      borderLeft: `3px solid ${primaryColor}`,
      backgroundColor: `${primaryColor}15`,
      padding: '8 12',
      marginVertical: 6,
      borderRadius: 3,
    },
    label: {
      fontSize: 8,
      color: '#595959',
      marginBottom: 3,
      textTransform: 'uppercase',
    },
    value: { fontSize: 22, fontWeight: 'bold', color: primaryColor },
  });

  return (
    <View style={styles.card}>
      <Text style={styles.label}>{config.label || 'Result'}</Text>
      <Text style={styles.value}>{displayValue}</Text>
    </View>
  );
}
