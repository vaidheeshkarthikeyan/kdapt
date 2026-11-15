import { View, Text, StyleSheet } from '@react-pdf/renderer';
import { DataTableSectionConfig, ReportData } from '../types';
import {
  buildCellFormatter,
  profileColumns,
  resolveEffectiveFormat,
} from '../dataTableFormatters';
import { collectAmountColumns } from '@/utils/amountFormat';
import { collectDateColumns } from '@/utils/dateFormat';
import {
  computePivot,
  isGrandTotalMarker,
  isSubtotalMarker,
  renderRowDimValue,
} from '../pivotUtils';

interface Props {
  config: DataTableSectionConfig;
  reportData: ReportData;
  primaryColor: string;
}

const styles = StyleSheet.create({
  table: { marginVertical: 6 },
  headerRow: {
    flexDirection: 'row',
    padding: '4 6',
  },
  headerCell: {
    fontSize: 8,
    color: '#ffffff',
    fontWeight: 'bold',
    flex: 1,
  },
  row: {
    flexDirection: 'row',
    padding: '3 6',
    borderBottom: '0.5px solid #f0f0f0',
  },
  rowAlt: { backgroundColor: '#fafafa' },
  rowSubtotal: { backgroundColor: '#fafafa', fontWeight: 'bold' as const },
  rowGrand: { backgroundColor: '#f0f0f0', fontWeight: 'bold' as const },
  cell: { fontSize: 8, color: '#262626', flex: 1 },
});

export default function PdfDataTableSection({
  config,
  reportData,
  primaryColor,
}: Props) {
  const { columns, rowsAsObjects } = reportData;
  const mode = config.mode ?? 'flat';

  if (mode === 'pivot' && config.pivot) {
    return (
      <PivotPdfTable
        config={config}
        reportData={reportData}
        primaryColor={primaryColor}
      />
    );
  }

  // Flat mode
  const visibleCols = columns.filter(
    (col) => !config.columnOverrides?.[col.name]?.hidden,
  );

  const displayRows = rowsAsObjects.slice(0, config.maxRows);

  // Sibling-aware money classification (mirrors S2DataTable) so derived
  // columns like Month_Over_Month_Change inherit currency formatting.
  const amountCols = collectAmountColumns(columns);
  const withSemantics = <T extends { name: string; semanticType?: unknown }>(
    col: T,
  ) =>
    amountCols.has(col.name) && !col.semanticType
      ? { ...col, semanticType: 'currency' }
      : col;

  // Date/datetime classification (mirrors S2DataTable). Applied as a
  // synthetic format override unless the user picked an explicit format.
  const dateCols = collectDateColumns(columns, displayRows.slice(0, 100));
  const effOverride = (name: string) => {
    const ov = config.columnOverrides?.[name];
    const dk = dateCols.get(name);
    return dk && !(ov?.format && ov.format !== 'auto')
      ? { ...ov, format: dk }
      : ov;
  };

  // Smart decimals (mirrors S2DataTable): profile the printed rows.
  const profiles = profileColumns(
    displayRows,
    visibleCols.map((c) => c.name),
  );

  const formatters = new Map(
    visibleCols.map((c) => [
      c.name,
      buildCellFormatter(
        withSemantics(c),
        effOverride(c.name),
        profiles.get(c.name),
      ),
    ]),
  );

  const cellAlign = (col: { name: string; type?: string }) => {
    const eff = resolveEffectiveFormat(
      withSemantics(col),
      effOverride(col.name),
    );
    return eff.align as 'left' | 'right' | 'center';
  };

  return (
    <View style={styles.table}>
      <View style={[styles.headerRow, { backgroundColor: primaryColor }]}>
        {visibleCols.map((col) => {
          const label = config.columnOverrides?.[col.name]?.label || col.name;
          return (
            <Text
              key={col.name}
              style={[styles.headerCell, { textAlign: cellAlign(col) }]}
            >
              {label}
            </Text>
          );
        })}
      </View>
      {displayRows.map((row, rowIdx) => (
        <View
          key={rowIdx}
          style={[
            styles.row,
            config.striped && rowIdx % 2 === 1 ? styles.rowAlt : {},
          ]}
        >
          {visibleCols.map((col) => (
            <Text
              key={col.name}
              style={[styles.cell, { textAlign: cellAlign(col) }]}
            >
              {formatters.get(col.name)!(row[col.name])}
            </Text>
          ))}
        </View>
      ))}
    </View>
  );
}

function PivotPdfTable({ config, reportData, primaryColor }: Props) {
  const { columns, rowsAsObjects } = reportData;
  const pivot = config.pivot!;
  const { rowKeys, cellColumns, rows } = computePivot(rowsAsObjects, pivot);
  void rowKeys;

  const colTypeMap = new Map(columns.map((c) => [c.name, c.type]));

  const dateCols = collectDateColumns(columns, rowsAsObjects.slice(0, 100));
  const effOverride = (name: string) => {
    const ov = config.columnOverrides?.[name];
    const dk = dateCols.get(name);
    return dk && !(ov?.format && ov.format !== 'auto')
      ? { ...ov, format: dk }
      : ov;
  };

  const headerCells: Array<{
    key: string;
    label: string;
    align: 'left' | 'right' | 'center';
  }> = [
    ...pivot.rows.map((r) => ({
      key: `__row__${r}`,
      label: config.columnOverrides?.[r]?.label ?? r,
      align: 'left' as const,
    })),
    ...cellColumns.map((cc) => {
      const label =
        Object.values(cc.colValues).join(' · ') +
        ` · ${cc.valueField.aggregation.toUpperCase()}(${cc.valueField.field})`;
      return { key: cc.key, label, align: 'right' as const };
    }),
  ];

  const valueFormatters = new Map(
    pivot.values.map((v) => [
      v.field,
      buildCellFormatter(
        { name: v.field, type: colTypeMap.get(v.field) },
        effOverride(v.field),
      ),
    ]),
  );

  const rowDimFormatters = new Map(
    pivot.rows.map((r) => [
      r,
      buildCellFormatter({ name: r, type: colTypeMap.get(r) }, effOverride(r)),
    ]),
  );

  return (
    <View style={styles.table}>
      <View style={[styles.headerRow, { backgroundColor: primaryColor }]}>
        {headerCells.map((h) => (
          <Text key={h.key} style={[styles.headerCell, { textAlign: h.align }]}>
            {h.label}
          </Text>
        ))}
      </View>
      {rows.map((r, idx) => {
        const rowStyle =
          r.kind === 'grand'
            ? styles.rowGrand
            : r.kind === 'subtotal'
              ? styles.rowSubtotal
              : config.striped && idx % 2 === 1
                ? styles.rowAlt
                : {};
        return (
          <View key={idx} style={[styles.row, rowStyle]}>
            {pivot.rows.map((dim) => {
              const raw = r.rowKeys[dim];
              let text: string;
              if (isGrandTotalMarker(raw)) text = 'Grand total';
              else if (isSubtotalMarker(raw)) text = '';
              else text = rowDimFormatters.get(dim)!(raw);
              return (
                <Text key={dim} style={styles.cell}>
                  {text || renderRowDimValue(raw)}
                </Text>
              );
            })}
            {cellColumns.map((cc) => (
              <Text key={cc.key} style={[styles.cell, { textAlign: 'right' }]}>
                {valueFormatters.get(cc.valueField.field)!(r.cells[cc.key])}
              </Text>
            ))}
          </View>
        );
      })}
    </View>
  );
}
