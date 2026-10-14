import { View, Text, Image, StyleSheet } from '@react-pdf/renderer';

interface Props {
  config: { height: number; theme?: string };
  /** PNG data URL returned by ECharts getDataURL({ type: 'png' }) */
  chartSvg?: string | null;
}

const styles = StyleSheet.create({
  wrapper: { marginVertical: 8 },
  placeholder: {
    backgroundColor: '#f5f5f5',
    borderStyle: 'dashed',
    borderWidth: 1,
    borderColor: '#d9d9d9',
    padding: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  placeholderText: { fontSize: 9, color: '#8c8c8c' },
});

export default function PdfChartSection({ config, chartSvg }: Props) {
  if (!chartSvg) {
    return (
      <View
        style={[
          styles.wrapper,
          styles.placeholder,
          { height: config.height || 200 },
        ]}
      >
        <Text style={styles.placeholderText}>Chart not available</Text>
      </View>
    );
  }

  // chartSvg is already a PNG data URL — use directly
  return (
    <View style={styles.wrapper}>
      <Image
        src={chartSvg}
        style={{
          width: '100%',
          height: config.height || 200,
          objectFit: 'contain',
        }}
      />
    </View>
  );
}
