// KDAPT Supply Chain Control Tower: forecasts, shortages, order
// recommendations, inbound pipeline, factory scorecard and red flags for the
// active ModelSet, produced by the supply-planner service.

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  Input,
  Row,
  Segmented,
  Select,
  Space,
  Spin,
  Table,
  Tabs,
  Tag,
  Tooltip,
  Typography,
  message,
} from 'antd';
import SyncOutlined from '@ant-design/icons/SyncOutlined';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import MessageOutlined from '@ant-design/icons/MessageOutlined';
import { Path } from '@/utils/enum';
import {
  Dashboard,
  fetchDashboard,
  Recommendation,
  RiskFlag,
  runPlanning,
  Scorecard,
  Shipment,
  SkuRow,
} from './api';
import { Chart, coverOption, inboundOption, outlookOption } from './charts';
import ParametersDrawer from './ParametersDrawer';
import SkuDrawer from './SkuDrawer';
import { useAccess } from '@/contexts/ModelSetContext';
import { PlanStatusTag, SeverityTag, UrgencyTag } from './tags';
import {
  PLAN_STATUS_COLOR,
  STATUS,
  usd,
  num,
  shortDate,
  PALETTE,
} from './theme';

const { Title, Text } = Typography;

const FLAG_LABEL: Record<string, string> = {
  STOCKOUT_RISK: 'Stockout risk',
  REORDER_OVERDUE: 'Order overdue',
  SHIPMENT_DELAYED: 'Shipment delayed',
  SUPPLIER_ON_TIME_DECLINE: 'Factory on-time decline',
  SUPPLIER_MATERIAL_SHORTAGE: 'Factory raw-material shortage',
  MATERIAL_PRICE_RISE: 'Raw-material price rise',
  SINGLE_SOURCE: 'Single-source A item',
  EXCESS_STOCK: 'Excess stock',
  DISCONTINUED_ON_ORDER: 'Discontinued but on order',
  SAGE_REORDER_MISSED: 'Missed by Sage reorder level',
};

const StatTile = ({
  title,
  value,
  sub,
  tone,
}: {
  title: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
  tone?: string;
}) => (
  <Card
    size="small"
    style={{ height: '100%' }}
    styles={{ body: { padding: '12px 16px' } }}
  >
    <Text type="secondary" style={{ fontSize: 13 }}>
      {title}
    </Text>
    <div
      style={{
        fontSize: 26,
        fontWeight: 600,
        color: tone,
        lineHeight: 1.3,
      }}
    >
      {value}
    </div>
    {sub && (
      <Text type="secondary" style={{ fontSize: 12 }}>
        {sub}
      </Text>
    )}
  </Card>
);

const Dot = ({ color }: { color: string }) => (
  <span
    style={{
      display: 'inline-block',
      width: 8,
      height: 8,
      borderRadius: 4,
      background: color,
      marginRight: 4,
    }}
  />
);

export default function SupplyChainPage() {
  const p = PALETTE;
  const { can } = useAccess();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [planning, setPlanning] = useState(false);
  const [paramsOpen, setParamsOpen] = useState(false);
  const [skuId, setSkuId] = useState<number | null>(null);
  const [urgency, setUrgency] = useState<string>('Act now');
  const [group, setGroup] = useState<string | undefined>();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [outlookGroup, setOutlookGroup] =
    useState<string>('All product groups');
  const [flagType, setFlagType] = useState<string | undefined>();

  const load = useCallback(async () => {
    setError(null);
    try {
      setData(await fetchDashboard());
    } catch (e: any) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const replan = async () => {
    setPlanning(true);
    const hide = message.loading(
      'Re-planning every SKU — forecasting, projecting stock, scoring factories…',
      0,
    );
    try {
      const r = await runPlanning();
      hide();
      message.success(
        `Plan refreshed: ${num(r.sku_count)} SKUs in ${num(r.seconds, 0)}s`,
      );
      await load();
    } catch (e: any) {
      hide();
      message.error(e.message);
    } finally {
      setPlanning(false);
    }
  };

  const groups = useMemo(
    () => (data?.byGroup || []).map((g) => g.product_group).sort(),
    [data],
  );

  const recs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.recommendations || []).filter(
      (r) =>
        (urgency === 'All' ||
          (urgency === 'Act now'
            ? ['Expedite', 'Order this week'].includes(r.urgency)
            : r.urgency === urgency)) &&
        (!group || r.product_group === group) &&
        (!q ||
          r.item_code.toLowerCase().includes(q) ||
          r.item_name.toLowerCase().includes(q)),
    );
  }, [data, urgency, group, search]);

  const skus = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.skus || []).filter(
      (s) =>
        (!statusFilter || s.plan_status === statusFilter) &&
        (!group || s.product_group === group) &&
        (!q ||
          s.item_code.toLowerCase().includes(q) ||
          s.item_name.toLowerCase().includes(q)),
    );
  }, [data, statusFilter, group, search]);

  const outlookRows = useMemo(
    () =>
      (data?.demandOutlook || []).filter(
        (r) =>
          outlookGroup === 'All product groups' ||
          r.product_group === outlookGroup,
      ),
    [data, outlookGroup],
  );

  const flags = useMemo(
    () =>
      (data?.flags || []).filter((f) => !flagType || f.flag_type === flagType),
    [data, flagType],
  );
  const flagCounts = useMemo(() => {
    const c: Record<string, number> = {};
    (data?.flags || []).forEach(
      (f) => (c[f.flag_type] = (c[f.flag_type] || 0) + 1),
    );
    return c;
  }, [data]);

  if (error) {
    return (
      <div style={{ padding: 32 }}>
        <Alert
          type="error"
          showIcon
          message="Could not load the Control Tower"
          description={error}
        />
      </div>
    );
  }
  if (!data) {
    return <Spin size="large" style={{ display: 'block', marginTop: 160 }} />;
  }
  if (!data.ready) {
    return (
      <div style={{ padding: 32 }}>
        <Alert
          type="info"
          showIcon
          message="No supply plan for this ModelSet"
          description={
            data.reason ||
            'Switch to the Supply Chain ModelSet, or run the planning engine against this database.'
          }
        />
      </div>
    );
  }

  const k = data.kpi!;
  const needAction = k.skus_critical + k.skus_at_risk + k.skus_order_now;
  const leadTimeWeeks = 10;

  const recColumns = [
    {
      title: 'SKU',
      key: 'sku',
      render: (_: any, r: Recommendation) => (
        <Space direction="vertical" size={0}>
          <a onClick={() => setSkuId(r.item_id)}>{r.item_code}</a>
          <Text type="secondary" style={{ fontSize: 12 }}>
            {r.item_name}
          </Text>
        </Space>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'plan_status',
      render: (v: any) => <PlanStatusTag status={v} />,
      filters: ['Critical', 'At Risk', 'Order Now', 'Healthy', 'Excess'].map(
        (s) => ({ text: s, value: s }),
      ),
      onFilter: (v: any, r: Recommendation) => r.plan_status === v,
    },
    {
      title: 'Stock position',
      key: 'pos',
      render: (_: any, r: Recommendation) => (
        <Space direction="vertical" size={0} style={{ fontSize: 12 }}>
          <span>On hand {num(r.on_hand_units)}</span>
          <Text type="secondary">
            In transit {num(r.in_transit_units)} · On order{' '}
            {num(r.on_order_units)}
          </Text>
        </Space>
      ),
    },
    {
      title: 'Weeks of supply',
      dataIndex: 'weeks_of_cover',
      align: 'right' as const,
      sorter: (a: Recommendation, b: Recommendation) =>
        a.weeks_of_cover - b.weeks_of_cover,
      render: (v: number) => num(v, 1),
    },
    {
      title: 'Runs out',
      dataIndex: 'projected_stockout_week',
      render: (v: string | null, r: Recommendation) =>
        v ? (
          <Tooltip title={`Short by up to ${num(r.max_shortage_units)} units`}>
            <Text type="danger">{shortDate(v)}</Text>
          </Tooltip>
        ) : (
          <Text type="secondary">—</Text>
        ),
    },
    {
      title: 'Urgency',
      dataIndex: 'urgency',
      render: (v: string) => <UrgencyTag urgency={v} />,
    },
    {
      title: 'Order by',
      dataIndex: 'order_by_date',
      sorter: (a: Recommendation, b: Recommendation) =>
        a.order_by_date.localeCompare(b.order_by_date),
      render: (v: string) => shortDate(v),
    },
    {
      title: 'Recommended order',
      key: 'order',
      render: (_: any, r: Recommendation) => (
        <Space direction="vertical" size={0} style={{ fontSize: 12 }}>
          <b>
            {num(r.recommended_qty)} units · {usd(r.estimated_cost_usd)}
          </b>
          <span>
            {r.recommended_supplier}
            {r.switch_from_preferred && (
              <Tooltip
                title={`Scores higher than the current preferred factory (${r.preferred_supplier})`}
              >
                <Tag color="blue" style={{ marginLeft: 6 }}>
                  Switch
                </Tag>
              </Tooltip>
            )}
          </span>
        </Space>
      ),
    },
  ];

  const tabs = [
    {
      key: 'orders',
      label: `Orders & shortages (${num(k.orders_due_now)} to act on)`,
      children: (
        <Space direction="vertical" size={12} style={{ width: '100%' }}>
          <Space wrap>
            <Segmented
              value={urgency}
              onChange={(v) => setUrgency(String(v))}
              options={[
                'Act now',
                'Expedite',
                'Order this week',
                'Order within 2 weeks',
                'Planned',
                'All',
              ]}
            />
            <Select
              allowClear
              placeholder="All product groups"
              value={group}
              onChange={setGroup}
              options={groups.map((g) => ({ value: g, label: g }))}
              style={{ width: 220 }}
            />
            <Input.Search
              allowClear
              placeholder="Search SKU"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ width: 220 }}
            />
            <Text type="secondary">
              {num(recs.length)} orders ·{' '}
              {usd(recs.reduce((a, r) => a + r.estimated_cost_usd, 0))}
            </Text>
          </Space>
          <Table<Recommendation>
            size="small"
            rowKey="item_id"
            dataSource={recs}
            columns={recColumns as any}
            pagination={{ pageSize: 15, showSizeChanger: false }}
            onRow={(r) => ({
              onClick: () => setSkuId(r.item_id),
              style: { cursor: 'pointer' },
            })}
          />
        </Space>
      ),
    },
    {
      key: 'stock',
      label: 'Stock & supply',
      children: (
        <Space direction="vertical" size={16} style={{ width: '100%' }}>
          <Row gutter={16}>
            <Col span={11}>
              <Card size="small" title="Weeks of supply by product group">
                <Text type="secondary" style={{ fontSize: 12 }}>
                  (On hand + in transit + on order) ÷ forecast weekly demand,
                  next 13 weeks.
                </Text>
                <Chart
                  option={coverOption(p, data.byGroup || [], leadTimeWeeks)}
                  height={320}
                />
              </Card>
            </Col>
            <Col span={13}>
              <Card size="small" title="Stock on hand vs stock on order">
                <Table
                  size="small"
                  rowKey="product_group"
                  pagination={false}
                  dataSource={data.byGroup}
                  columns={[
                    { title: 'Product group', dataIndex: 'product_group' },
                    {
                      title: 'On hand',
                      dataIndex: 'on_hand_units',
                      align: 'right',
                      render: (v) => num(v),
                    },
                    {
                      title: 'In transit',
                      dataIndex: 'in_transit_units',
                      align: 'right',
                      render: (v) => num(v),
                    },
                    {
                      title: 'On order',
                      dataIndex: 'on_order_units',
                      align: 'right',
                      render: (v) => num(v),
                    },
                    {
                      title: 'Stock value',
                      dataIndex: 'stock_value_usd',
                      align: 'right',
                      render: (v) => usd(v, true),
                    },
                    {
                      title: 'Forecast 13w',
                      dataIndex: 'forecast_next_13w',
                      align: 'right',
                      render: (v) => num(v),
                    },
                    {
                      title: 'SKUs at risk',
                      dataIndex: 'skus_at_risk',
                      align: 'right',
                      render: (v) => (v ? <Text type="danger">{v}</Text> : 0),
                    },
                  ]}
                />
              </Card>
            </Col>
          </Row>
          <Card
            size="small"
            title="All SKUs"
            extra={
              <Space>
                <Select
                  allowClear
                  placeholder="Any status"
                  value={statusFilter}
                  onChange={setStatusFilter}
                  options={[
                    'Critical',
                    'At Risk',
                    'Order Now',
                    'Healthy',
                    'Excess',
                    'Discontinued',
                  ].map((s) => ({
                    value: s,
                    label: s,
                  }))}
                  style={{ width: 150 }}
                />
                <Input.Search
                  allowClear
                  placeholder="Search SKU"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  style={{ width: 200 }}
                />
              </Space>
            }
          >
            <Table<SkuRow>
              size="small"
              rowKey="item_id"
              dataSource={skus}
              pagination={{ pageSize: 12, showSizeChanger: false }}
              onRow={(r) => ({
                onClick: () => setSkuId(r.item_id),
                style: { cursor: 'pointer' },
              })}
              columns={[
                {
                  title: 'SKU',
                  render: (_, r) => (
                    <Space direction="vertical" size={0}>
                      <a>{r.item_code}</a>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {r.item_name}
                      </Text>
                    </Space>
                  ),
                },
                { title: 'Group', dataIndex: 'product_group' },
                { title: 'ABC', dataIndex: 'abc_class', width: 55 },
                {
                  title: 'Status',
                  dataIndex: 'plan_status',
                  render: (v) => <PlanStatusTag status={v} />,
                },
                {
                  title: 'On hand',
                  dataIndex: 'on_hand_units',
                  align: 'right',
                  render: (v) => num(v),
                },
                {
                  title: 'In transit',
                  dataIndex: 'in_transit_units',
                  align: 'right',
                  render: (v) => num(v),
                },
                {
                  title: 'On order',
                  dataIndex: 'on_order_units',
                  align: 'right',
                  render: (v) => num(v),
                },
                {
                  title: 'Weeks of supply',
                  dataIndex: 'weeks_of_cover',
                  align: 'right',
                  sorter: (a, b) => a.weeks_of_cover - b.weeks_of_cover,
                  render: (v) => num(v, 1),
                },
                {
                  title: 'Safety stock',
                  dataIndex: 'safety_stock_units',
                  align: 'right',
                  render: (v) => num(v),
                },
                {
                  title: 'Sage reorder lvl',
                  dataIndex: 'sage_reorder_level',
                  align: 'right',
                  render: (v) => num(v),
                },
                {
                  title: 'Runs out',
                  dataIndex: 'projected_stockout_week',
                  render: (v) =>
                    v ? <Text type="danger">{shortDate(v)}</Text> : '—',
                },
              ]}
            />
          </Card>
        </Space>
      ),
    },
    {
      key: 'inbound',
      label: `Inbound & in transit (${num(k.containers_in_transit)} containers)`,
      children: (
        <Space direction="vertical" size={16} style={{ width: '100%' }}>
          <Card
            size="small"
            title="Inbound purchase orders by expected arrival week ($ value)"
          >
            <Chart
              option={inboundOption(p, data.inboundByWeek || [])}
              height={280}
            />
          </Card>
          <Card size="small" title="Containers on the water and at port">
            <Table<Shipment>
              size="small"
              rowKey="shipment_id"
              dataSource={data.shipments}
              pagination={{ pageSize: 10, showSizeChanger: false }}
              columns={[
                {
                  title: 'Container',
                  render: (_, s) => (
                    <Space direction="vertical" size={0}>
                      <span>{s.container_number}</span>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {s.vessel_name}
                      </Text>
                    </Space>
                  ),
                },
                { title: 'Factory', dataIndex: 'supplier_name' },
                {
                  title: 'Route',
                  render: (_, s) =>
                    `${s.port_of_loading} → ${s.port_of_discharge}`,
                },
                {
                  title: 'Status',
                  dataIndex: 'shipment_status',
                  render: (v) => <Tag>{v}</Tag>,
                },
                {
                  title: 'Original ETA',
                  dataIndex: 'original_eta',
                  render: (v) => shortDate(v),
                },
                {
                  title: 'Current ETA',
                  render: (_, s) =>
                    s.delay_days > 0 ? (
                      <Tooltip title={s.delay_reason}>
                        <Text type="danger">
                          {shortDate(s.current_eta)} (+{s.delay_days}d)
                        </Text>
                      </Tooltip>
                    ) : (
                      shortDate(s.current_eta)
                    ),
                  sorter: (a, b) => a.delay_days - b.delay_days,
                },
                { title: 'SKUs', dataIndex: 'skus', align: 'right' },
                {
                  title: 'SKUs at risk',
                  dataIndex: 'skus_at_risk',
                  align: 'right',
                  render: (v) => (v ? <Text type="danger">{v}</Text> : 0),
                },
                {
                  title: 'Value',
                  dataIndex: 'value_usd',
                  align: 'right',
                  render: (v) => usd(v),
                },
              ]}
            />
          </Card>
        </Space>
      ),
    },
    {
      key: 'forecast',
      label: 'Demand forecast',
      children: (
        <Card
          size="small"
          title="Demand outlook — next 26 weeks vs the same weeks last year"
          extra={
            <Select
              value={outlookGroup}
              onChange={setOutlookGroup}
              options={['All product groups', ...groups].map((g) => ({
                value: g,
                label: g,
              }))}
              style={{ width: 240 }}
            />
          }
        >
          <Text type="secondary" style={{ fontSize: 12 }}>
            Weekly units. Seasonal forecast per SKU (product-group seasonality ×
            SKU level and trend), summed; shaded band = 80% range. Backtested
            accuracy {num(k.forecast_accuracy_pct, 0)}% (4-week buckets, last 13
            weeks).
          </Text>
          <Chart option={outlookOption(p, outlookRows)} height={380} />
        </Card>
      ),
    },
    {
      key: 'factories',
      label: 'Factories',
      children: (
        <Table<Scorecard>
          size="small"
          rowKey="supplier_id"
          dataSource={data.scorecard}
          pagination={false}
          columns={[
            {
              title: 'Factory',
              render: (_, s) => (
                <Space direction="vertical" size={0}>
                  <span>{s.supplier_name}</span>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    {s.country} · preferred for {s.skus_preferred} SKUs
                  </Text>
                </Space>
              ),
            },
            {
              title: 'Risk',
              dataIndex: 'risk_level',
              render: (v) => <SeverityTag severity={v} />,
            },
            {
              title: 'On-time (26w)',
              dataIndex: 'on_time_pct_recent_26w',
              align: 'right',
              sorter: (a, b) =>
                a.on_time_pct_recent_26w - b.on_time_pct_recent_26w,
              render: (v, s) => (
                <span>
                  {num(v, 0)}%{' '}
                  <Text
                    type={s.on_time_change_pts <= -10 ? 'danger' : 'secondary'}
                    style={{ fontSize: 12 }}
                  >
                    ({s.on_time_change_pts >= 0 ? '+' : ''}
                    {num(s.on_time_change_pts, 0)} pts)
                  </Text>
                </span>
              ),
            },
            {
              title: 'On-time (12m)',
              dataIndex: 'on_time_pct_12m',
              align: 'right',
              render: (v) => `${num(v, 0)}%`,
            },
            {
              title: 'Avg days late',
              dataIndex: 'avg_days_late_when_late',
              align: 'right',
              render: (v) => num(v, 1),
            },
            {
              title: 'Reject rate',
              dataIndex: 'reject_rate_pct_12m',
              align: 'right',
              render: (v) => `${num(v, 2)}%`,
            },
            {
              title: 'Raw material',
              dataIndex: 'worst_material_status',
              render: (v) => (
                <Text
                  style={{
                    color:
                      v === 'Critical'
                        ? STATUS.critical
                        : v === 'Low'
                          ? STATUS.serious
                          : undefined,
                  }}
                >
                  {v}
                </Text>
              ),
            },
            {
              title: 'Capacity used (13w)',
              dataIndex: 'capacity_utilisation_pct',
              align: 'right',
              render: (v) => `${num(v, 0)}%`,
            },
            {
              title: 'Delayed containers',
              dataIndex: 'delayed_shipments',
              align: 'right',
            },
            {
              title: 'Open PO value',
              dataIndex: 'open_po_value_usd',
              align: 'right',
              render: (v) => usd(v, true),
            },
            {
              title: 'Score',
              dataIndex: 'overall_score',
              align: 'right',
              sorter: (a, b) => a.overall_score - b.overall_score,
              render: (v) => <b>{num(v, 1)}</b>,
            },
          ]}
        />
      ),
    },
    {
      key: 'flags',
      label: `Red flags (${num(k.flags_high)} high)`,
      children: (
        <Space direction="vertical" size={12} style={{ width: '100%' }}>
          <Space wrap>
            <Tag.CheckableTag
              checked={!flagType}
              onChange={() => setFlagType(undefined)}
            >
              All ({num((data.flags || []).length)})
            </Tag.CheckableTag>
            {Object.entries(flagCounts)
              .sort((a, b) => b[1] - a[1])
              .map(([t, c]) => (
                <Tag.CheckableTag
                  key={t}
                  checked={flagType === t}
                  onChange={() => setFlagType(t)}
                >
                  {FLAG_LABEL[t] || t} ({c})
                </Tag.CheckableTag>
              ))}
          </Space>
          <Table<RiskFlag>
            size="small"
            rowKey="flag_id"
            dataSource={flags}
            pagination={{ pageSize: 15, showSizeChanger: false }}
            onRow={(f) => ({
              onClick: () => f.item_id && setSkuId(f.item_id),
              style: { cursor: f.item_id ? 'pointer' : 'default' },
            })}
            columns={[
              {
                title: 'Severity',
                dataIndex: 'severity',
                width: 110,
                render: (v) => <SeverityTag severity={v} />,
              },
              {
                title: 'Type',
                dataIndex: 'flag_type',
                width: 210,
                render: (v) => FLAG_LABEL[v] || v,
              },
              { title: 'What KDAPT found', dataIndex: 'message' },
              {
                title: 'Value at risk',
                dataIndex: 'value_at_risk_usd',
                align: 'right',
                width: 120,
                render: (v) => (v ? usd(v) : '—'),
              },
            ]}
          />
        </Space>
      ),
    },
  ];

  return (
    <div
      style={{
        padding: '20px 28px',
        minHeight: '100%',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          justifyContent: 'space-between',
          gap: 16,
        }}
      >
        <div>
          <Title level={3} style={{ margin: 0 }}>
            Supply Chain Control Tower
          </Title>
          <Text type="secondary">
            Plan as of {shortDate(data.run?.as_of_date)} · {num(k.skus_total)}{' '}
            SKUs · {num((data.scorecard || []).length)} factories · last planned{' '}
            {data.run?.run_at
              ? new Date(data.run.run_at).toLocaleString('en-US')
              : '—'}
          </Text>
        </div>
        <Space>
          {can('ask') && (
            <Link href={Path.Home}>
              <Button icon={<MessageOutlined />}>Ask KDAPT</Button>
            </Link>
          )}
          {can('analyze') && (
            <>
              <Button
                icon={<SettingOutlined />}
                onClick={() => setParamsOpen(true)}
              >
                Planning parameters
              </Button>
              <Button
                type="primary"
                icon={<SyncOutlined spin={planning} />}
                loading={planning}
                onClick={replan}
              >
                {planning ? 'Re-planning…' : 'Re-run plan'}
              </Button>
            </>
          )}
        </Space>
      </div>

      <Row gutter={[12, 12]} style={{ marginTop: 16 }}>
        <Col xs={24} md={8} xl={5}>
          <StatTile
            title="SKUs needing action"
            value={num(needAction)}
            tone={needAction ? STATUS.critical : undefined}
            sub={
              <span>
                <Dot color={PLAN_STATUS_COLOR.Critical} />
                {num(k.skus_critical)} critical ·{' '}
                <Dot color={PLAN_STATUS_COLOR['At Risk']} />
                {num(k.skus_at_risk)} at risk ·{' '}
                <Dot color={PLAN_STATUS_COLOR['Order Now']} />
                {num(k.skus_order_now)} order now
              </span>
            }
          />
        </Col>
        <Col xs={24} md={8} xl={4}>
          <StatTile
            title="Orders to place now"
            value={num(k.orders_due_now)}
            sub={`${usd(k.orders_due_now_value_usd, true)} · ${num(k.orders_overdue)} overdue · ${num(k.factory_switches)} factory switches`}
          />
        </Col>
        <Col xs={24} md={8} xl={4}>
          <StatTile
            title="Stock on hand"
            value={usd(k.stock_value_usd, true)}
            sub={`Median ${num(k.median_weeks_of_cover, 1)} weeks of supply`}
          />
        </Col>
        <Col xs={24} md={8} xl={4}>
          <StatTile
            title="Stock on order"
            value={usd(k.open_po_value_usd, true)}
            sub={`${usd(k.in_transit_value_usd, true)} in transit · ${num(k.containers_in_transit)} containers`}
          />
        </Col>
        <Col xs={24} md={8} xl={3}>
          <StatTile
            title="Forecast accuracy"
            value={`${num(k.forecast_accuracy_pct, 0)}%`}
            sub="Backtest, 4-week buckets"
          />
        </Col>
        <Col xs={24} md={8} xl={4}>
          <StatTile
            title="High-severity red flags"
            value={num(k.flags_high)}
            tone={k.flags_high ? STATUS.critical : undefined}
            sub={`plus ${num(k.flags_medium)} medium · ${num(k.flags_low)} low`}
          />
        </Col>
      </Row>

      <Card style={{ marginTop: 16 }} styles={{ body: { paddingTop: 4 } }}>
        {(data.recommendations || []).length === 0 &&
        (data.flags || []).length === 0 ? (
          <Empty description="Nothing to act on" />
        ) : (
          <Tabs items={tabs} />
        )}
      </Card>

      <SkuDrawer itemId={skuId} onClose={() => setSkuId(null)} />
      <ParametersDrawer
        open={paramsOpen}
        onClose={() => setParamsOpen(false)}
        onSavedAndReplan={replan}
      />
    </div>
  );
}
