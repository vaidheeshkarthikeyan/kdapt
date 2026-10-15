import { useEffect, useState } from 'react';
import {
  Alert,
  Descriptions,
  Drawer,
  Empty,
  Progress,
  Space,
  Spin,
  Table,
  Tag,
  Typography,
} from 'antd';
import { fetchSku, SkuDetail, SupplierOption } from './api';
import { Chart, skuDemandOption, skuStockOption } from './charts';
import { PlanStatusTag, SeverityTag } from './tags';
import { PALETTE, gbp, num, shortDate } from './theme';

const { Text, Title } = Typography;

const scoreCell = (color: string) => (v: number) => (
  <Progress
    percent={Math.round(v * 100)}
    size="small"
    strokeColor={color}
    format={(p) => `${p}`}
    style={{ width: 90, margin: 0 }}
  />
);

export default function SkuDrawer({
  itemId,
  onClose,
}: {
  itemId: number | null;
  onClose: () => void;
}) {
  const pal = PALETTE;
  const score = scoreCell(pal.series.actual);
  const [detail, setDetail] = useState<SkuDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (itemId === null) return;
    setDetail(null);
    setError(null);
    fetchSku(itemId)
      .then(setDetail)
      .catch((e) => setError(e.message));
  }, [itemId]);

  const p = detail?.plan;
  const rec = detail?.recommendation;

  return (
    <Drawer
      open={itemId !== null}
      onClose={onClose}
      width={980}
      destroyOnClose
      title={
        p ? (
          <Space size={12} wrap>
            <span>
              {p.item_code} · {p.item_name}
            </span>
            <PlanStatusTag status={p.plan_status} />
            <Tag>{p.product_group}</Tag>
            <Tag>Class {p.abc_class}</Tag>
          </Space>
        ) : (
          'SKU detail'
        )
      }
    >
      {error && <Alert type="error" showIcon message={error} />}
      {!detail && !error && (
        <Spin style={{ display: 'block', marginTop: 80 }} />
      )}
      {detail && p && (
        <Space direction="vertical" size={20} style={{ width: '100%' }}>
          {rec ? (
            <Alert
              type={
                rec.urgency === 'Expedite'
                  ? 'error'
                  : rec.urgency === 'Planned'
                    ? 'info'
                    : 'warning'
              }
              showIcon
              message={
                <span>
                  <b>
                    Order {num(rec.recommended_qty)} units from{' '}
                    {rec.recommended_supplier}
                  </b>{' '}
                  · {rec.urgency} · need by {shortDate(rec.need_by_date)} · est.{' '}
                  {gbp(rec.estimated_cost_gbp)}
                </span>
              }
              description={
                <span>
                  {rec.action}
                  {rec.switch_from_preferred && (
                    <>
                      {' '}
                      Recommended over the current preferred factory (
                      {p.preferred_supplier}) — see the factory comparison
                      below.
                    </>
                  )}
                </span>
              }
            />
          ) : (
            <Alert
              type="success"
              showIcon
              message="No order needed within the planning horizon."
            />
          )}

          <Descriptions size="small" column={3} bordered>
            <Descriptions.Item label="On hand">
              {num(p.on_hand_units)}
            </Descriptions.Item>
            <Descriptions.Item label="In transit">
              {num(p.in_transit_units)}
            </Descriptions.Item>
            <Descriptions.Item label="On order">
              {num(p.on_order_units)}
            </Descriptions.Item>
            <Descriptions.Item label="Weeks of supply">
              {num(p.weeks_of_cover, 1)}
            </Descriptions.Item>
            <Descriptions.Item label="Avg weekly demand (13w)">
              {num(p.avg_weekly_demand_next_13w, 1)}
            </Descriptions.Item>
            <Descriptions.Item label="Safety stock">
              {num(p.safety_stock_units)}
            </Descriptions.Item>
            <Descriptions.Item label="Reorder point">
              {num(p.reorder_point_units)}
            </Descriptions.Item>
            <Descriptions.Item label="Sage reorder level">
              {num(p.sage_reorder_level)}{' '}
              {!p.sage_reorder_would_trigger &&
                ['Critical', 'At Risk'].includes(p.plan_status) && (
                  <Text type="danger">(no Sage alert)</Text>
                )}
            </Descriptions.Item>
            <Descriptions.Item label="Lead time">
              {num(p.lead_time_weeks, 1)} weeks
            </Descriptions.Item>
            <Descriptions.Item label="Projected stockout">
              {shortDate(p.projected_stockout_week)}
            </Descriptions.Item>
            <Descriptions.Item label="Next inbound">
              {shortDate(p.next_inbound_eta)}
            </Descriptions.Item>
            <Descriptions.Item label="Forecast accuracy">
              {p.forecast_wape_pct === null
                ? '—'
                : `${num(100 - p.forecast_wape_pct, 0)}%`}
            </Descriptions.Item>
          </Descriptions>

          <div>
            <Title level={5} style={{ marginBottom: 4 }}>
              Demand — actual vs forecast
            </Title>
            <Text type="secondary">
              Weekly units. Shaded band = 80% forecast range.
            </Text>
            <Chart option={skuDemandOption(pal, detail)} height={260} />
          </div>

          <div>
            <Title level={5} style={{ marginBottom: 4 }}>
              Projected stock
            </Title>
            <Text type="secondary">
              On hand + inbound deliveries − planned demand (forecast, or
              confirmed orders if higher), week by week.
            </Text>
            <Chart option={skuStockOption(pal, detail)} height={260} />
          </div>

          <div>
            <Title level={5}>Factory comparison</Title>
            <Table<SupplierOption>
              size="small"
              rowKey="supplier_id"
              pagination={false}
              dataSource={detail.options}
              columns={[
                {
                  title: 'Factory',
                  dataIndex: 'supplier_name',
                  render: (v, r) => (
                    <Space direction="vertical" size={0}>
                      <Text strong={r.score_rank === 1}>
                        {r.score_rank === 1 && '★ '}
                        {v}
                      </Text>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {r.country}
                        {r.is_preferred ? ' · current preferred' : ''}
                      </Text>
                    </Space>
                  ),
                },
                {
                  title: 'Score',
                  dataIndex: 'total_score',
                  render: (v) => <b>{num(v, 1)}</b>,
                  width: 70,
                },
                { title: 'Price', dataIndex: 'price_score', render: score },
                {
                  title: 'Lead time',
                  dataIndex: 'lead_time_score',
                  render: score,
                },
                {
                  title: 'On-time',
                  dataIndex: 'on_time_score',
                  render: score,
                },
                {
                  title: 'Quality',
                  dataIndex: 'quality_score',
                  render: score,
                },
                {
                  title: 'Raw material',
                  dataIndex: 'material_score',
                  render: score,
                },
                {
                  title: 'Terms',
                  render: (_, r) => (
                    <Space
                      direction="vertical"
                      size={0}
                      style={{ fontSize: 12 }}
                    >
                      <span>
                        {gbp(r.unit_price_gbp)} · MOQ{' '}
                        {num(r.minimum_order_quantity)}
                      </span>
                      <span>
                        {r.lead_time_days} days ·{' '}
                        {r.can_meet_need_date ? (
                          <Text type="success">meets need date</Text>
                        ) : (
                          <Text type="danger">
                            {r.weeks_late_vs_need}w late
                          </Text>
                        )}
                      </span>
                      <span>
                        On-time {num(r.on_time_pct_recent_26w, 0)}% (26w) ·
                        rejects {num(r.reject_rate_pct_12m, 1)}%
                      </span>
                    </Space>
                  ),
                },
              ]}
            />
            <Text type="secondary" style={{ fontSize: 12 }}>
              Component scores are 0–100 relative to the other approved
              factories; the weights are editable in Planning parameters.
            </Text>
          </div>

          <div>
            <Title level={5}>Inbound purchase orders</Title>
            {detail.inbound.length ? (
              <Table
                size="small"
                rowKey={(r) => `${r.document_no}-${r.expected_arrival_date}`}
                pagination={false}
                dataSource={detail.inbound}
                columns={[
                  { title: 'PO', dataIndex: 'document_no' },
                  { title: 'Factory', dataIndex: 'supplier_name' },
                  {
                    title: 'Status',
                    dataIndex: 'line_status',
                    render: (v) => <Tag>{v}</Tag>,
                  },
                  {
                    title: 'Units',
                    dataIndex: 'units',
                    align: 'right',
                    render: (v) => num(v),
                  },
                  {
                    title: 'Container',
                    render: (_, r) =>
                      r.container_number
                        ? `${r.container_number} · ${r.vessel_name}`
                        : '—',
                  },
                  {
                    title: 'Expected',
                    render: (_, r) => (
                      <span>
                        {shortDate(r.expected_arrival_date)}
                        {r.delay_days ? (
                          <Text type="danger">
                            {' '}
                            (+{r.delay_days}d, {r.delay_reason})
                          </Text>
                        ) : null}
                      </span>
                    ),
                  },
                ]}
              />
            ) : (
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description="Nothing on order or in transit"
              />
            )}
          </div>

          <Space size={32} align="start" wrap>
            <div>
              <Title level={5}>Raw materials</Title>
              {detail.materials.map((m) => {
                const rise =
                  (m.price_index_now / m.price_index_3m_ago - 1) * 100;
                return (
                  <div key={m.material}>
                    {m.material} · {num(m.kg_per_unit, 2)} kg/unit · price{' '}
                    <Text type={rise >= 10 ? 'danger' : 'secondary'}>
                      {rise >= 0 ? '+' : ''}
                      {num(rise, 1)}% in 3 months
                    </Text>
                  </div>
                );
              })}
            </div>
            <div style={{ maxWidth: 520 }}>
              <Title level={5}>Red flags</Title>
              {detail.flags.length ? (
                detail.flags.map((f, i) => (
                  <div key={i} style={{ marginBottom: 6 }}>
                    <SeverityTag severity={f.severity} />{' '}
                    <span>{f.message}</span>
                  </div>
                ))
              ) : (
                <Text type="secondary">None</Text>
              )}
            </div>
          </Space>
        </Space>
      )}
    </Drawer>
  );
}
