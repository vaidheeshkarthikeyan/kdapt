import { getActiveModelSetId, getStoredToken } from '@/utils/auth';

// Client for /api/v1/supply_chain/* (proxied to the supply-planner service).

export type PlanStatus =
  | 'Critical'
  | 'At Risk'
  | 'Order Now'
  | 'Healthy'
  | 'Excess'
  | 'Discontinued';

export interface Kpi {
  skus_critical: number;
  skus_at_risk: number;
  skus_order_now: number;
  skus_excess: number;
  skus_healthy: number;
  skus_total: number;
  stock_value_gbp: number;
  open_po_value_gbp: number;
  median_weeks_of_cover: number;
  forecast_accuracy_pct: number;
  orders_due_now: number;
  orders_due_now_value_gbp: number;
  orders_overdue: number;
  factory_switches: number;
  in_transit_value_gbp: number;
  containers_in_transit: number;
  flags_high: number;
  flags_medium: number;
  flags_low: number;
}

export interface Recommendation {
  item_id: number;
  item_code: string;
  item_name: string;
  product_group: string;
  abc_class: string;
  plan_status: PlanStatus;
  on_hand_units: number;
  in_transit_units: number;
  on_order_units: number;
  weeks_of_cover: number;
  projected_stockout_week: string | null;
  max_shortage_units: number;
  forecast_next_13w: number;
  recommended_qty: number;
  need_by_date: string;
  order_by_date: string;
  urgency: 'Expedite' | 'Order this week' | 'Order within 2 weeks' | 'Planned';
  unit_price_gbp: number;
  estimated_cost_gbp: number;
  lead_time_days: number;
  supplier_score: number;
  switch_from_preferred: boolean;
  action: string;
  recommended_supplier: string;
  preferred_supplier: string;
  alternative_supplier: string | null;
  alternative_score: number | null;
}

export interface Shipment {
  shipment_id: number;
  container_number: string;
  vessel_name: string;
  supplier_name: string;
  port_of_loading: string;
  port_of_discharge: string;
  original_eta: string;
  current_eta: string;
  delay_days: number;
  delay_reason: string | null;
  shipment_status: string;
  lines: number;
  skus: number;
  units: number;
  value_gbp: number;
  skus_at_risk: number;
}

export interface Scorecard {
  supplier_id: number;
  supplier_name: string;
  country: string;
  skus_supplied: number;
  skus_preferred: number;
  recent_receipts: number;
  on_time_pct_12m: number;
  on_time_pct_recent_26w: number;
  on_time_change_pts: number;
  avg_days_late_when_late: number;
  reject_rate_pct_12m: number;
  capacity_utilisation_pct: number;
  worst_material_status: 'OK' | 'Low' | 'Critical';
  open_po_value_gbp: number;
  in_transit_value_gbp: number;
  delayed_shipments: number;
  overall_score: number;
  risk_level: 'High' | 'Medium' | 'Low';
}

export interface RiskFlag {
  flag_id: number;
  flag_type: string;
  severity: 'High' | 'Medium' | 'Low';
  message: string;
  item_id: number | null;
  item_code: string | null;
  supplier_id: number | null;
  supplier_name: string | null;
  shipment_id: number | null;
  value_at_risk_gbp: number | null;
}

export interface SkuRow {
  item_id: number;
  item_code: string;
  item_name: string;
  product_group: string;
  abc_class: string;
  lifecycle_status: string;
  plan_status: PlanStatus;
  on_hand_units: number;
  in_transit_units: number;
  on_order_units: number;
  weeks_of_cover: number;
  avg_weekly_demand_next_13w: number;
  forecast_next_13w: number;
  safety_stock_units: number;
  reorder_point_units: number;
  sage_reorder_level: number;
  projected_stockout_week: string | null;
  next_inbound_eta: string | null;
  forecast_wape_pct: number | null;
  stock_value_gbp: number;
}

export interface GroupRow {
  product_group: string;
  skus: number;
  on_hand_units: number;
  in_transit_units: number;
  on_order_units: number;
  stock_value_gbp: number;
  open_po_value_gbp: number;
  forecast_next_13w: number;
  weeks_of_cover: number;
  skus_at_risk: number;
}

export interface OutlookRow {
  product_group: string;
  week_start: string;
  forecast_units: number;
  halfwidth_sq: number; // sum of squared SKU 80% half-widths for the week
  last_year_units: number;
}

export interface InboundWeek {
  week_start: string;
  stage: 'In transit' | 'On order';
  value_gbp: number;
  units: number;
}

export interface Dashboard {
  ready: boolean;
  reason?: string;
  run?: { run_id: number; run_at: string; as_of_date: string; seconds: number };
  kpi?: Kpi;
  byGroup?: GroupRow[];
  demandOutlook?: OutlookRow[];
  recommendations?: Recommendation[];
  shipments?: Shipment[];
  inboundByWeek?: InboundWeek[];
  scorecard?: Scorecard[];
  flags?: RiskFlag[];
  skus?: SkuRow[];
}

export interface SupplierOption {
  supplier_id: number;
  supplier_name: string;
  country: string;
  unit_price_gbp: number;
  minimum_order_quantity: number;
  lead_time_days: number;
  is_preferred: boolean;
  price_score: number;
  lead_time_score: number;
  on_time_score: number;
  quality_score: number;
  material_score: number;
  can_meet_need_date: boolean;
  weeks_late_vs_need: number;
  total_score: number;
  score_rank: number;
  on_time_pct_12m: number;
  on_time_pct_recent_26w: number;
  reject_rate_pct_12m: number;
  worst_material_status: string;
  risk_level: string;
}

export interface SkuDetail {
  plan: SkuRow & {
    carton_quantity: number;
    standard_cost_gbp: number;
    selling_price_gbp: number;
    lead_time_weeks: number;
    first_below_safety_week: string | null;
    max_shortage_units: number;
    preferred_supplier: string;
    weeks_of_cover_on_hand: number;
    sage_reorder_would_trigger: boolean;
  };
  history: { week_start: string; units: number }[];
  forecast: {
    week_start: string;
    forecast_units: number;
    lower_80_units: number;
    upper_80_units: number;
    committed_units: number;
    planned_demand_units: number;
  }[];
  projection: {
    week_start: string;
    opening_units: number;
    inbound_units: number;
    demand_units: number;
    closing_units: number;
    safety_stock_units: number;
    is_below_safety: boolean;
    is_stockout: boolean;
  }[];
  inbound: {
    document_no: string;
    supplier_name: string;
    line_status: string;
    units: number;
    unit_buying_price_gbp: number;
    promised_arrival_date: string;
    expected_arrival_date: string;
    container_number: string | null;
    vessel_name: string | null;
    delay_days: number | null;
    delay_reason: string | null;
  }[];
  options: SupplierOption[];
  materials: {
    material: string;
    kg_per_unit: number;
    price_index_now: number;
    price_index_3m_ago: number;
  }[];
  recommendation: (Recommendation & { recommended_supplier: string }) | null;
  flags: { flag_type: string; severity: string; message: string }[];
}

export interface PlanningParameter {
  parameter_name: string;
  parameter_value: number;
  unit: string;
  description: string;
  updated_at: string;
}

export interface RunResult {
  run_id: number;
  sku_count: number;
  seconds: number;
  status_counts: Record<string, number>;
  flag_counts: Record<string, number>;
}

async function call<T>(action: string, body: Record<string, any> = {}) {
  const headers: Record<string, string> = {
    'content-type': 'application/json',
  };
  const modelSetId = getActiveModelSetId();
  if (modelSetId !== null) headers['x-model-set-id'] = String(modelSetId);
  const token = getStoredToken();
  if (token) headers.authorization = `Bearer ${token}`;
  const res = await fetch(`/api/v1/supply_chain/${action}`, {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.error || `Request failed (${res.status})`);
  return data as T;
}

export const fetchDashboard = () => call<Dashboard>('dashboard');
export const fetchSku = (itemId: number) => call<SkuDetail>('sku', { itemId });
export const fetchParameters = () => call<PlanningParameter[]>('parameters');
export const updateParameters = (updates: Record<string, number>) =>
  call<PlanningParameter[]>('parameters-update', { updates });
export const runPlanning = () => call<RunResult>('run');
