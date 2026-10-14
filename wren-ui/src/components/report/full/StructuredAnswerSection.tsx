// Renders the four structured-answer blocks (executive summary, KPI grid,
// key findings, narrative, recommendations) produced by the
// /v1/full-reports pipeline. Replaces the flat-markdown answer used by the
// existing Report tab.

import { Card, Col, Row, Typography } from 'antd';
import RiseOutlined from '@ant-design/icons/RiseOutlined';
import FallOutlined from '@ant-design/icons/FallOutlined';
import ThunderboltOutlined from '@ant-design/icons/ThunderboltOutlined';
import BulbOutlined from '@ant-design/icons/BulbOutlined';
import styled from 'styled-components';
import MarkdownBlock from '@/components/editor/MarkdownBlock';
import type { StructuredAnswer } from './types';

const { Title, Paragraph, Text } = Typography;

const SectionCard = styled.div`
  background: var(--gray-1);
  border: 1px solid var(--gray-4);
  border-radius: 6px;
  padding: 16px 20px;
  margin-bottom: 16px;
`;

const SummaryBanner = styled(SectionCard)`
  background: linear-gradient(90deg, var(--geekblue-1), var(--gray-1));
  border-left: 4px solid var(--geekblue-5);
`;

const KpiTile = styled(Card).attrs({ size: 'small', bordered: true })`
  text-align: left;
  .kpi-label {
    color: var(--gray-7);
    font-size: 12px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
  }
  .kpi-value {
    font-size: 24px;
    font-weight: 600;
    color: var(--gray-9);
    line-height: 1.2;
    margin-top: 4px;
  }
  .kpi-change {
    font-size: 12px;
    margin-top: 4px;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .kpi-change.up {
    color: var(--green-6);
  }
  .kpi-change.down {
    color: var(--red-6);
  }
`;

const FindingsList = styled.ul`
  margin: 0;
  padding-left: 20px;
  li {
    margin-bottom: 6px;
    color: var(--gray-8);
  }
`;

const RecommendationsCallout = styled(SectionCard)`
  background: var(--gold-1);
  border-left: 4px solid var(--gold-6);
`;

function changeDirection(change?: string | null): 'up' | 'down' | 'flat' {
  if (!change) return 'flat';
  const s = change.trim();
  if (s.startsWith('+')) return 'up';
  if (s.startsWith('-') || s.startsWith('−')) return 'down';
  return 'flat';
}

interface Props {
  answer: StructuredAnswer;
  rowCount: number;
  generatedAt?: string;
}

export default function StructuredAnswerSection({
  answer,
  rowCount,
  generatedAt,
}: Props) {
  const hasKpis = answer.kpis && answer.kpis.length > 0;
  const hasFindings = answer.key_findings && answer.key_findings.length > 0;
  const hasRecommendations =
    answer.recommendations && answer.recommendations.length > 0;

  return (
    <div>
      <div className="d-flex justify-between align-center mb-2">
        <Title level={4} style={{ margin: 0 }}>
          Executive Summary
        </Title>
        <Text type="secondary" style={{ fontSize: 12 }}>
          Computed across all {rowCount.toLocaleString()} rows
          {generatedAt ? ` · ${new Date(generatedAt).toLocaleString()}` : ''}
        </Text>
      </div>

      {answer.executive_summary && (
        <SummaryBanner>
          <Paragraph style={{ margin: 0, fontSize: 15 }}>
            {answer.executive_summary}
          </Paragraph>
        </SummaryBanner>
      )}

      {hasKpis && (
        <Row gutter={[12, 12]} className="mb-4">
          {answer.kpis.map((k, i) => {
            const dir = changeDirection(k.change);
            return (
              <Col key={i} xs={12} sm={8} md={6}>
                <KpiTile>
                  <div className="kpi-label">{k.label}</div>
                  <div className="kpi-value">{k.value}</div>
                  {k.change && (
                    <div className={`kpi-change ${dir}`}>
                      {dir === 'up' && <RiseOutlined />}
                      {dir === 'down' && <FallOutlined />}
                      <span>{k.change}</span>
                    </div>
                  )}
                </KpiTile>
              </Col>
            );
          })}
        </Row>
      )}

      {hasFindings && (
        <SectionCard>
          <Title level={5} style={{ marginTop: 0 }}>
            <ThunderboltOutlined className="mr-2 gold-6" />
            Key Findings
          </Title>
          <FindingsList>
            {answer.key_findings.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </FindingsList>
        </SectionCard>
      )}

      {answer.narrative && (
        <SectionCard>
          <Title level={5} style={{ marginTop: 0 }}>
            Narrative
          </Title>
          <MarkdownBlock content={answer.narrative} />
        </SectionCard>
      )}

      {hasRecommendations && (
        <RecommendationsCallout>
          <Title level={5} style={{ marginTop: 0 }}>
            <BulbOutlined className="mr-2 gold-6" />
            Recommendations
          </Title>
          <FindingsList>
            {answer.recommendations.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </FindingsList>
        </RecommendationsCallout>
      )}
    </div>
  );
}
