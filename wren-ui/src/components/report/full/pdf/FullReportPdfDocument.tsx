// @react-pdf/renderer document for the Full Report. Renders the structured
// answer on the cover page, then one PDF page per output of the shared
// pagination engine — so the PDF page count matches what the viewer sees
// in PaginatedRecordsTable.tsx.

import { Document, Page, View, Text, StyleSheet } from '@react-pdf/renderer';
import { paginate } from '../paginationEngine';
import type {
  ColumnMeta,
  FullReportData,
  GroupByConfig,
  RenderRow,
} from '../types';

const NUMERIC_HINTS = [
  'int',
  'float',
  'double',
  'decimal',
  'numeric',
  'number',
];
const isNumeric = (t?: string) =>
  NUMERIC_HINTS.some((h) => (t || '').toLowerCase().includes(h));

function formatCell(v: any, num: boolean): string {
  if (v === null || v === undefined) return '';
  if (num && typeof v === 'number') {
    return v.toLocaleString(undefined, { maximumFractionDigits: 2 });
  }
  if (typeof v === 'object') {
    try {
      return JSON.stringify(v);
    } catch {
      return String(v);
    }
  }
  return String(v);
}

// Hard-truncate cell text to keep rows single-line. Without this, very long
// strings in narrow columns make @react-pdf wrap character-by-character,
// which makes one row 18 lines tall and overflows into the next column.
function truncateCell(s: string, maxChars: number): string {
  if (s.length <= maxChars) return s;
  return s.slice(0, Math.max(1, maxChars - 1)) + '…';
}

// Choose paper + font based on column count. Wide tables (lots of columns)
// need bigger paper and smaller text to stay readable.
function pickPaperConfig(columnCount: number) {
  if (columnCount <= 8) {
    return { size: 'A4' as const, fontSize: 8, headerFontSize: 8 };
  }
  if (columnCount <= 14) {
    return { size: 'A3' as const, fontSize: 7, headerFontSize: 7 };
  }
  return { size: 'A3' as const, fontSize: 6, headerFontSize: 6 };
}

// Compute proportional column widths. Numeric/boolean columns get a small
// share, dates a moderate one, text columns scaled by their longest sample
// value. Floor each column at a minimum so headers don't wrap per-character.
function buildProportionalWidths(
  columns: ColumnMeta[],
  rows: any[][],
): { widths: string[]; charBudgets: number[] } {
  const SAMPLE = Math.min(50, rows.length);
  const naturalScores = columns.map((col, ci) => {
    const t = (col.type || '').toLowerCase();
    const headerLen = col.name.length;
    if (NUMERIC_HINTS.some((h) => t.includes(h))) {
      return Math.max(headerLen, 8);
    }
    if (t.includes('bool')) return Math.max(headerLen, 5);
    if (t.includes('date') || t.includes('time')) {
      return Math.max(headerLen, 18);
    }
    // Text/categorical: use longest sample value, capped.
    let longest = headerLen;
    for (let i = 0; i < SAMPLE; i++) {
      const v = rows[i]?.[ci];
      if (v != null) {
        const s = typeof v === 'string' ? v : String(v);
        if (s.length > longest) longest = s.length;
        if (longest >= 60) break;
      }
    }
    return Math.min(60, Math.max(headerLen, longest));
  });

  // Apply minimum floor so no column gets squeezed to a couple of points.
  const totalCols = columns.length;
  const minFloor = Math.max(4, Math.floor(80 / totalCols));
  const floored = naturalScores.map((s) => Math.max(s, minFloor));
  const total = floored.reduce((a, b) => a + b, 0);
  const widths = floored.map((s) => `${((s / total) * 100).toFixed(2)}%`);
  // The char budget per column is roughly proportional to its width — used
  // to truncate long values so they don't trigger character-by-character
  // vertical wrap inside @react-pdf.
  const charBudgets = floored.map((s) => Math.max(4, Math.floor(s * 1.0)));
  return { widths, charBudgets };
}

const styles = StyleSheet.create({
  page: {
    padding: 32,
    fontFamily: 'Helvetica',
    fontSize: 9,
    color: '#262626',
    backgroundColor: '#ffffff',
  },
  pageHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    fontSize: 8,
    color: '#8c8c8c',
    marginBottom: 8,
    paddingBottom: 4,
    borderBottomWidth: 1,
    borderBottomColor: '#d9d9d9',
    borderBottomStyle: 'solid',
  },
  pageTitle: {
    fontSize: 14,
    fontWeight: 700,
    color: '#1f1f1f',
    marginBottom: 12,
  },
  metaText: { fontSize: 8, color: '#8c8c8c' },
  section: { marginBottom: 12 },
  sectionTitle: {
    fontSize: 11,
    fontWeight: 700,
    color: '#1f1f1f',
    marginBottom: 6,
  },
  paragraph: { fontSize: 10, lineHeight: 1.4, color: '#262626' },
  summaryBanner: {
    backgroundColor: '#f0f5ff',
    borderLeftWidth: 3,
    borderLeftColor: '#2f54eb',
    borderLeftStyle: 'solid',
    padding: 10,
    marginBottom: 12,
  },
  kpiRow: { flexDirection: 'row', flexWrap: 'wrap', marginBottom: 12 },
  kpiTile: {
    width: '24%',
    marginRight: '1%',
    marginBottom: 8,
    padding: 8,
    border: '1pt solid #d9d9d9',
    borderRadius: 3,
  },
  kpiLabel: { fontSize: 7, color: '#595959', textTransform: 'uppercase' },
  kpiValue: { fontSize: 14, fontWeight: 700, color: '#1f1f1f', marginTop: 2 },
  kpiChange: { fontSize: 8, marginTop: 2, color: '#8c8c8c' },
  kpiChangeUp: { color: '#52c41a' },
  kpiChangeDown: { color: '#f5222d' },
  bulletList: { marginLeft: 8 },
  bulletRow: { flexDirection: 'row', marginBottom: 3 },
  bullet: { width: 8 },
  bulletText: { flex: 1, fontSize: 10, color: '#262626' },
  recommendations: {
    backgroundColor: '#fffbe6',
    borderLeftWidth: 3,
    borderLeftColor: '#faad14',
    borderLeftStyle: 'solid',
    padding: 10,
    marginBottom: 12,
  },
  table: { display: 'flex', flexDirection: 'column', width: '100%' },
  tableHeader: {
    flexDirection: 'row',
    backgroundColor: '#fafafa',
    borderBottomWidth: 2,
    borderBottomColor: '#8c8c8c',
    borderBottomStyle: 'solid',
  },
  tableRow: {
    flexDirection: 'row',
    borderBottomWidth: 0.5,
    borderBottomColor: '#e8e8e8',
    borderBottomStyle: 'solid',
  },
  tableRowSubtotal: {
    flexDirection: 'row',
    backgroundColor: '#e6f4ff',
    borderBottomWidth: 0.5,
    borderBottomColor: '#91caff',
    borderBottomStyle: 'solid',
  },
  tableRowGrandTotal: {
    flexDirection: 'row',
    backgroundColor: '#d9d9d9',
    borderTopWidth: 1,
    borderTopColor: '#262626',
    borderTopStyle: 'solid',
  },
  cell: {
    padding: '4 6',
    fontSize: 8,
  },
  cellHeader: {
    padding: '5 6',
    fontSize: 8,
    fontWeight: 700,
    color: '#262626',
  },
  cellNumeric: { textAlign: 'right' },
  cellSubtotal: { fontWeight: 700 },
  pageFooter: {
    position: 'absolute',
    bottom: 16,
    left: 32,
    right: 32,
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
});

interface Props {
  data: FullReportData;
  groupByConfig: GroupByConfig;
  rowsPerPage?: number;
}

function changeStyle(change?: string | null) {
  if (!change) return undefined;
  const s = change.trim();
  if (s.startsWith('+')) return styles.kpiChangeUp;
  if (s.startsWith('-') || s.startsWith('−')) return styles.kpiChangeDown;
  return undefined;
}

function CoverPage({ data }: { data: FullReportData }) {
  const a = data.structuredAnswer;
  const reportTitle = data.question || 'Records Report';
  return (
    <Page size="A4" style={styles.page}>
      <View style={styles.pageHeader}>
        <Text>{reportTitle}</Text>
        <Text>{new Date(data.generatedAt).toLocaleString()}</Text>
      </View>

      <Text style={styles.pageTitle}>Executive Summary</Text>
      <Text style={styles.metaText}>
        Computed across all {data.rowCount.toLocaleString()} rows
      </Text>

      {a.executive_summary ? (
        <View style={styles.summaryBanner}>
          <Text style={styles.paragraph}>{a.executive_summary}</Text>
        </View>
      ) : null}

      {a.kpis && a.kpis.length > 0 ? (
        <View style={styles.kpiRow}>
          {a.kpis.map((k, i) => (
            <View key={i} style={styles.kpiTile}>
              <Text style={styles.kpiLabel}>{k.label}</Text>
              <Text style={styles.kpiValue}>{k.value}</Text>
              {k.change ? (
                <Text style={[styles.kpiChange, changeStyle(k.change) || {}]}>
                  {k.change}
                </Text>
              ) : null}
            </View>
          ))}
        </View>
      ) : null}

      {a.key_findings && a.key_findings.length > 0 ? (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Key Findings</Text>
          <View style={styles.bulletList}>
            {a.key_findings.map((f, i) => (
              <View key={i} style={styles.bulletRow}>
                <Text style={styles.bullet}>•</Text>
                <Text style={styles.bulletText}>{f}</Text>
              </View>
            ))}
          </View>
        </View>
      ) : null}

      {a.narrative ? (
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Narrative</Text>
          <Text style={styles.paragraph}>{a.narrative}</Text>
        </View>
      ) : null}

      {a.recommendations && a.recommendations.length > 0 ? (
        <View style={styles.recommendations}>
          <Text style={styles.sectionTitle}>Recommendations</Text>
          <View style={styles.bulletList}>
            {a.recommendations.map((r, i) => (
              <View key={i} style={styles.bulletRow}>
                <Text style={styles.bullet}>→</Text>
                <Text style={styles.bulletText}>{r}</Text>
              </View>
            ))}
          </View>
        </View>
      ) : null}

      <View style={styles.pageFooter} fixed>
        <Text style={styles.metaText}>{reportTitle}</Text>
        <Text
          style={styles.metaText}
          render={({ pageNumber, totalPages }) =>
            `Page ${pageNumber} of ${totalPages}`
          }
          fixed
        />
      </View>
    </Page>
  );
}

function RecordsPage({
  columns,
  rows,
  page,
  reportTitle,
  generatedAt,
  paper,
}: {
  columns: ColumnMeta[];
  rows: any[][];
  page: { pageNumber: number; totalPages: number; rows: RenderRow[] };
  reportTitle: string;
  generatedAt: string;
  paper: { size: 'A4' | 'A3'; fontSize: number; headerFontSize: number };
}) {
  const { widths, charBudgets } = buildProportionalWidths(columns, rows);
  const numericFlags = columns.map((c) => isNumeric(c.type));

  return (
    <Page size={paper.size} orientation="landscape" style={styles.page}>
      <View style={styles.pageHeader}>
        <Text>{reportTitle}</Text>
        <Text>{new Date(generatedAt).toLocaleString()}</Text>
      </View>

      <View style={styles.table}>
        <View style={styles.tableHeader} fixed>
          {columns.map((c, i) => (
            <Text
              key={c.name}
              style={[
                styles.cellHeader,
                { width: widths[i], fontSize: paper.headerFontSize },
                numericFlags[i] ? styles.cellNumeric : {},
              ]}
              // Hard cap to one line — without this, @react-pdf falls back
              // to per-character vertical wrap for narrow columns, which is
              // what produced the unreadable PDF earlier.
              wrap={false}
            >
              {truncateCell(c.name, charBudgets[i])}
            </Text>
          ))}
        </View>

        {page.rows.map((r, ri) => {
          const rowStyle =
            r.kind === 'subtotal'
              ? styles.tableRowSubtotal
              : r.kind === 'grand_total'
                ? styles.tableRowGrandTotal
                : styles.tableRow;
          const isTotal = r.kind === 'subtotal' || r.kind === 'grand_total';

          return (
            <View key={ri} style={rowStyle} wrap={false}>
              {columns.map((_c, ci) => {
                const num = numericFlags[ci];
                const val = r.values[ci];
                const showLabel =
                  isTotal && ci === 0 && (val === null || val === undefined);
                const raw = showLabel
                  ? r.label || ''
                  : formatCell(val, num);
                return (
                  <Text
                    key={ci}
                    style={[
                      styles.cell,
                      { width: widths[ci], fontSize: paper.fontSize },
                      num ? styles.cellNumeric : {},
                      isTotal ? styles.cellSubtotal : {},
                    ]}
                    wrap={false}
                  >
                    {truncateCell(raw, charBudgets[ci])}
                  </Text>
                );
              })}
            </View>
          );
        })}
      </View>

      <View style={styles.pageFooter} fixed>
        <Text style={styles.metaText}>{reportTitle}</Text>
        <Text
          style={styles.metaText}
          render={({ pageNumber, totalPages }) =>
            `Page ${pageNumber} of ${totalPages}`
          }
          fixed
        />
      </View>
    </Page>
  );
}

export default function FullReportPdfDocument({
  data,
  groupByConfig,
  rowsPerPage,
}: Props) {
  // Wide tables get bumped up to A3 landscape with smaller font so each
  // column has enough horizontal room to render without per-character wrap.
  const paper = pickPaperConfig(data.columns.length);
  // Aim for roughly one engine "page" per physical landscape page so the
  // logical pagination (group breaks etc.) lines up with physical pages.
  // The user can override this via the toolbar.
  const recordPages = paginate(data.rows, data.columns, groupByConfig, {
    rowsPerPage: rowsPerPage ?? 25,
  });

  return (
    <Document>
      <CoverPage data={data} />
      {recordPages.map((p) => (
        <RecordsPage
          key={p.pageNumber}
          columns={data.columns}
          rows={data.rows}
          page={p}
          reportTitle={data.question || 'Records Report'}
          generatedAt={data.generatedAt}
          paper={paper}
        />
      ))}
    </Document>
  );
}
