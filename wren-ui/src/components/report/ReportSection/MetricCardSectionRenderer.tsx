import { useMemo } from 'react';
import styled from 'styled-components';
import { MetricCardSectionConfig, ReportData } from '../types';

interface Props {
  config: MetricCardSectionConfig;
  reportData: ReportData;
  primaryColor?: string;
}

const CardWrapper = styled.div<{ $primaryColor: string }>`
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  background: ${(p) => p.$primaryColor}12;
  border-left: 4px solid ${(p) => p.$primaryColor};
  border-radius: 4px;
  padding: 16px 24px;
  min-width: 180px;
  max-width: 100%;
`;

const CardLabel = styled.div`
  font-size: 13px;
  color: var(--gray-7);
  margin-bottom: 6px;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.03em;
`;

const CardValue = styled.div<{ $primaryColor: string }>`
  font-size: 32px;
  font-weight: 700;
  color: ${(p) => p.$primaryColor};
  line-height: 1.1;
`;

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

export default function MetricCardSectionRenderer({
  config,
  reportData,
  primaryColor = '#1890ff',
}: Props) {
  const value = useMemo(() => {
    const row = reportData.rowsAsObjects[config.rowIndex ?? 0];
    if (!row) return null;

    // Auto-detect: if no column specified, find first numeric column
    const col =
      config.valueColumn ||
      (() => {
        const firstNumeric = reportData.columns.find((c) => {
          const v = row[c.name];
          return v !== null && v !== undefined && !isNaN(Number(v));
        });
        return firstNumeric?.name;
      })();

    return col ? row[col] : null;
  }, [config, reportData]);

  const displayValue = formatValue(
    value,
    config.format,
    config.prefix,
    config.suffix,
  );

  return (
    <CardWrapper $primaryColor={primaryColor}>
      <CardLabel>{config.label || 'Result'}</CardLabel>
      <CardValue $primaryColor={primaryColor}>{displayValue}</CardValue>
    </CardWrapper>
  );
}
