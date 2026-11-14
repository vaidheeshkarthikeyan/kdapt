"""
Read-side queries for the Supply Chain Control Tower page.

The database link is high-latency (~0.5 s per round trip from the compose
network), so each screen is fetched in ONE query: every section below is a
SQL constant, and dashboard() / sku_detail() wrap them as JSON subqueries of
a single SELECT.
"""

from __future__ import annotations

import datetime as dt
import decimal

import psycopg2
from psycopg2.extras import RealDictCursor

URGENCY_ORDER = ("CASE r.urgency WHEN 'Expedite' THEN 1 WHEN 'Order this week' THEN 2 "
                 "WHEN 'Order within 2 weeks' THEN 3 ELSE 4 END")
SEVERITY_ORDER = "CASE f.severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END"

# ── single-row sections (merged into one "kpi" object) ─────────────────────
RUN = """SELECT run_id, run_at, as_of_date, triggered_by, sku_count, seconds
         FROM kdapt_plan.planning_run ORDER BY run_id DESC LIMIT 1"""

KPI_SKU = """
    SELECT count(*) FILTER (WHERE plan_status = 'Critical')   AS skus_critical,
           count(*) FILTER (WHERE plan_status = 'At Risk')    AS skus_at_risk,
           count(*) FILTER (WHERE plan_status = 'Order Now')  AS skus_order_now,
           count(*) FILTER (WHERE plan_status = 'Excess')     AS skus_excess,
           count(*) FILTER (WHERE plan_status = 'Healthy')    AS skus_healthy,
           count(*)                                           AS skus_total,
           sum(stock_value_usd)                               AS stock_value_usd,
           sum(open_po_value_usd)                             AS open_po_value_usd,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY weeks_of_cover)
               FILTER (WHERE lifecycle_status <> 'Discontinued' AND avg_weekly_demand_next_13w > 0)
                                                              AS median_weeks_of_cover,
           100 - sum(forecast_wape_pct * forecast_next_13w) FILTER (WHERE forecast_wape_pct IS NOT NULL)
                 / nullif(sum(forecast_next_13w) FILTER (WHERE forecast_wape_pct IS NOT NULL), 0)
                                                              AS forecast_accuracy_pct
    FROM kdapt_plan.sku_plan"""

KPI_ORDERS = """
    SELECT count(*) FILTER (WHERE urgency IN ('Expedite', 'Order this week'))   AS orders_due_now,
           coalesce(sum(estimated_cost_usd) FILTER (WHERE urgency IN ('Expedite', 'Order this week')), 0)
                                                                                AS orders_due_now_value_usd,
           count(*) FILTER (WHERE urgency = 'Expedite')                         AS orders_overdue,
           count(*) FILTER (WHERE switch_from_preferred)                        AS factory_switches
    FROM kdapt_plan.order_recommendation"""

KPI_TRANSIT = """
    SELECT coalesce(sum((quantity_ordered - quantity_received) * unit_buying_price_usd), 0) AS in_transit_value_usd,
           count(DISTINCT shipment_id)                                                     AS containers_in_transit
    FROM sage.pop_order_line WHERE line_status IN ('Shipped', 'At Port')"""

KPI_FLAGS = """
    SELECT count(*) FILTER (WHERE severity = 'High')   AS flags_high,
           count(*) FILTER (WHERE severity = 'Medium') AS flags_medium,
           count(*) FILTER (WHERE severity = 'Low')    AS flags_low
    FROM kdapt_plan.risk_flag"""

# ── list sections ───────────────────────────────────────────────────────────
BY_GROUP = """
    SELECT p.product_group,
           count(*)                                                        AS skus,
           sum(p.on_hand_units)                                            AS on_hand_units,
           sum(p.in_transit_units)                                         AS in_transit_units,
           sum(p.on_order_units)                                           AS on_order_units,
           sum(p.stock_value_usd)                                          AS stock_value_usd,
           sum(p.open_po_value_usd)                                        AS open_po_value_usd,
           sum(p.forecast_next_13w)                                        AS forecast_next_13w,
           round(sum(p.on_hand_units + p.in_transit_units + p.on_order_units)
                 / nullif(sum(p.avg_weekly_demand_next_13w), 0), 1)        AS weeks_of_cover,
           count(*) FILTER (WHERE p.plan_status IN ('Critical', 'At Risk')) AS skus_at_risk
    FROM kdapt_plan.sku_plan p
    WHERE p.lifecycle_status <> 'Discontinued'
    GROUP BY 1 ORDER BY sum(p.forecast_next_13w) DESC"""

# forecast for the horizon vs actuals for the same weeks last year, by product group
DEMAND_OUTLOOK = """
    WITH f AS (
        SELECT p.product_group, d.week_start, sum(d.forecast_units) AS forecast_units,
               -- SKU errors are not perfectly correlated: combine the range half-widths in quadrature
               sum((d.upper_80_units - d.forecast_units) ^ 2) AS halfwidth_sq
        FROM kdapt_plan.demand_forecast d JOIN kdapt_plan.sku_plan p USING (item_id)
        GROUP BY 1, 2),
    ly AS (
        SELECT p.product_group, (h.week_start + 364) AS week_start, sum(h.units) AS last_year_units
        FROM kdapt_plan.sales_history_weekly h JOIN kdapt_plan.sku_plan p USING (item_id)
        GROUP BY 1, 2)
    SELECT f.product_group, f.week_start, f.forecast_units, f.halfwidth_sq,
           coalesce(ly.last_year_units, 0) AS last_year_units
    FROM f LEFT JOIN ly USING (product_group, week_start)
    ORDER BY 1, 2"""

RECOMMENDATIONS = f"""
    SELECT r.item_id, p.item_code, p.item_name, p.product_group, p.abc_class, p.plan_status,
           p.on_hand_units, p.in_transit_units, p.on_order_units, p.weeks_of_cover,
           p.projected_stockout_week, p.max_shortage_units, p.forecast_next_13w,
           r.recommended_qty, r.need_by_date, r.order_by_date, r.urgency, r.unit_price_usd,
           r.estimated_cost_usd, r.lead_time_days, r.supplier_score, r.switch_from_preferred, r.action,
           s.supplier_name AS recommended_supplier, ps.supplier_name AS preferred_supplier,
           a.supplier_name AS alternative_supplier, r.alternative_score
    FROM kdapt_plan.order_recommendation r
    JOIN kdapt_plan.sku_plan p USING (item_id)
    JOIN sage.pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
    JOIN sage.pl_supplier_account ps ON ps.supplier_id = r.preferred_supplier_id
    LEFT JOIN sage.pl_supplier_account a ON a.supplier_id = r.alternative_supplier_id
    ORDER BY {URGENCY_ORDER}, r.need_by_date, r.estimated_cost_usd DESC"""

SHIPMENTS = """
    SELECT sh.shipment_id, sh.container_number, sh.vessel_name, s.supplier_name, sh.port_of_loading,
           sh.port_of_discharge, sh.original_eta, sh.current_eta, sh.delay_days, sh.delay_reason,
           sh.shipment_status,
           count(l.pop_order_line_id)                                                        AS lines,
           count(DISTINCT l.item_id)                                                         AS skus,
           sum(l.quantity_ordered - l.quantity_received)                                     AS units,
           sum((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_usd)         AS value_usd,
           count(DISTINCT l.item_id) FILTER (WHERE p.plan_status IN ('Critical', 'At Risk')) AS skus_at_risk
    FROM sage.pop_shipment sh
    JOIN sage.pl_supplier_account s USING (supplier_id)
    JOIN sage.pop_order_line l ON l.shipment_id = sh.shipment_id AND l.line_status IN ('Shipped', 'At Port')
    LEFT JOIN kdapt_plan.sku_plan p ON p.item_id = l.item_id
    WHERE sh.shipment_status <> 'Delivered'
    GROUP BY sh.shipment_id, s.supplier_name
    ORDER BY sh.delay_days DESC, sh.current_eta"""

INBOUND_BY_WEEK = """
    SELECT date_trunc('week', l.expected_arrival_date)::date AS week_start,
           CASE WHEN l.line_status IN ('Shipped', 'At Port') THEN 'In transit' ELSE 'On order' END AS stage,
           sum((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_usd) AS value_usd,
           sum(l.quantity_ordered - l.quantity_received) AS units
    FROM sage.pop_order_line l
    WHERE l.line_status NOT IN ('Received', 'Cancelled')
    GROUP BY 1, 2 ORDER BY 1, 2"""

SCORECARD = """
    SELECT * FROM kdapt_plan.supplier_scorecard
    ORDER BY CASE risk_level WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, overall_score"""

FLAGS = f"""
    SELECT f.flag_id, f.flag_type, f.severity, f.message, f.item_id, p.item_code, f.supplier_id,
           s.supplier_name, f.shipment_id, f.value_at_risk_usd, f.detected_on
    FROM kdapt_plan.risk_flag f
    LEFT JOIN kdapt_plan.sku_plan p USING (item_id)
    LEFT JOIN sage.pl_supplier_account s ON s.supplier_id = f.supplier_id
    ORDER BY {SEVERITY_ORDER}, f.value_at_risk_usd DESC NULLS LAST"""

SKUS = """
    SELECT item_id, item_code, item_name, product_group, abc_class, lifecycle_status, plan_status,
           on_hand_units, in_transit_units, on_order_units, weeks_of_cover, avg_weekly_demand_next_13w,
           forecast_next_13w, safety_stock_units, reorder_point_units, sage_reorder_level,
           projected_stockout_week, next_inbound_eta, forecast_wape_pct, stock_value_usd
    FROM kdapt_plan.sku_plan
    ORDER BY CASE plan_status WHEN 'Critical' THEN 1 WHEN 'At Risk' THEN 2 WHEN 'Order Now' THEN 3
                              WHEN 'Excess' THEN 4 WHEN 'Healthy' THEN 5 ELSE 6 END, forecast_next_13w DESC"""

# ── SKU detail sections (parameter: %(item)s) ──────────────────────────────
SKU_PLAN = """
    SELECT p.*, i.carton_quantity, i.standard_cost_usd, i.selling_price_usd, i.launch_date,
           ps.supplier_name AS preferred_supplier
    FROM kdapt_plan.sku_plan p JOIN sage.stock_item i USING (item_id)
    JOIN sage.pl_supplier_account ps ON ps.supplier_id = i.primary_supplier_id
    WHERE p.item_id = %(item)s"""

# the 78 complete weeks before the first forecast week
SKU_HISTORY = """
    WITH first_fc AS (SELECT min(week_start) AS w FROM kdapt_plan.demand_forecast WHERE item_id = %(item)s)
    SELECT g.week_start::date AS week_start, coalesce(h.units, 0) AS units
    FROM first_fc, generate_series(first_fc.w - 7 * 78, first_fc.w - 7, interval '7 day') g(week_start)
    LEFT JOIN kdapt_plan.sales_history_weekly h ON h.item_id = %(item)s AND h.week_start = g.week_start::date
    ORDER BY 1"""

SKU_FORECAST = """SELECT week_start, forecast_units, lower_80_units, upper_80_units, committed_units, planned_demand_units
                  FROM kdapt_plan.demand_forecast WHERE item_id = %(item)s ORDER BY week_start"""

SKU_PROJECTION = """SELECT week_start, opening_units, inbound_units, demand_units, closing_units,
                           safety_stock_units, is_below_safety, is_stockout
                    FROM kdapt_plan.projected_stock WHERE item_id = %(item)s ORDER BY week_start"""

SKU_INBOUND = """
    SELECT o.document_no, s.supplier_name, l.line_status, l.quantity_ordered - l.quantity_received AS units,
           l.unit_buying_price_usd, l.promised_arrival_date, l.expected_arrival_date,
           sh.container_number, sh.vessel_name, sh.delay_days, sh.delay_reason
    FROM sage.pop_order_line l JOIN sage.pop_order o USING (pop_order_id)
    JOIN sage.pl_supplier_account s ON s.supplier_id = o.supplier_id
    LEFT JOIN sage.pop_shipment sh ON sh.shipment_id = l.shipment_id
    WHERE l.item_id = %(item)s AND l.line_status NOT IN ('Received', 'Cancelled')
    ORDER BY l.expected_arrival_date"""

SKU_OPTIONS = """
    SELECT o.supplier_id, s.supplier_name, s.country, o.unit_price_usd, o.minimum_order_quantity,
           o.lead_time_days, o.is_preferred, o.price_score, o.lead_time_score, o.on_time_score,
           o.quality_score, o.material_score, o.can_meet_need_date, o.weeks_late_vs_need,
           o.total_score, o.score_rank, sc.on_time_pct_12m, sc.on_time_pct_recent_26w,
           sc.reject_rate_pct_12m, sc.worst_material_status, sc.risk_level
    FROM kdapt_plan.supplier_option_score o
    JOIN sage.pl_supplier_account s USING (supplier_id)
    LEFT JOIN kdapt_plan.supplier_scorecard sc USING (supplier_id)
    WHERE o.item_id = %(item)s ORDER BY o.score_rank"""

SKU_MATERIALS = """
    SELECT rm.name AS material, m.kg_per_unit,
           (SELECT price_index FROM sage.raw_material_price p WHERE p.material_id = m.material_id
            ORDER BY price_month DESC LIMIT 1) AS price_index_now,
           (SELECT price_index FROM sage.raw_material_price p WHERE p.material_id = m.material_id
            ORDER BY price_month DESC OFFSET 3 LIMIT 1) AS price_index_3m_ago
    FROM sage.stock_item_material m JOIN sage.raw_material rm USING (material_id)
    WHERE m.item_id = %(item)s"""

SKU_RECOMMENDATION = """
    SELECT r.*, s.supplier_name AS recommended_supplier, a.supplier_name AS alternative_supplier
    FROM kdapt_plan.order_recommendation r
    JOIN sage.pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
    LEFT JOIN sage.pl_supplier_account a ON a.supplier_id = r.alternative_supplier_id
    WHERE r.item_id = %(item)s"""

SKU_FLAGS = """SELECT flag_type, severity, message FROM kdapt_plan.risk_flag WHERE item_id = %(item)s
               ORDER BY CASE severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END"""

PARAMETERS = """SELECT parameter_name, parameter_value, unit, description, updated_at
                FROM kdapt_plan.planning_parameter
                WHERE parameter_name <> 'as_of_date_yyyymmdd' ORDER BY parameter_name"""


# ─────────────────────────────────────────────────────────────────────────────
def _clean(v):
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def rows(conn, sql: str, params=None) -> list[dict]:
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, params or ())
        return [{k: _clean(v) for k, v in r.items()} for r in cur.fetchall()]


def one(conn, sql: str, params=None) -> dict:
    r = rows(conn, sql, params)
    return r[0] if r else {}


def _json_select(conn, sections: dict[str, tuple[str, bool]], params=None) -> dict:
    """Run every section as a JSON subquery of one SELECT; sections map name -> (sql, single_row)."""
    cols = []
    for name, (sql, single) in sections.items():
        agg = "row_to_json(t)" if single else "coalesce(json_agg(t), '[]'::json)"
        cols.append(f'(SELECT {agg} FROM ({sql}) t) AS "{name}"')
    with conn.cursor() as cur:
        # no params -> no %-interpolation, so a literal % in the SQL stays harmless
        cur.execute("SELECT " + ", ".join(cols), params) if params else cur.execute("SELECT " + ", ".join(cols))
        return dict(zip([d[0] for d in cur.description], cur.fetchone()))


def has_plan(conn) -> bool:
    return bool(one(conn, "SELECT to_regclass('kdapt_plan.planning_run') IS NOT NULL "
                          "AND to_regclass('kdapt_plan.sku_plan') IS NOT NULL AS ok").get("ok"))


def latest_run_id(conn):
    """Latest planning run id, or None when this database has no plan (one round trip)."""
    try:
        return one(conn, "SELECT max(run_id) AS run_id FROM kdapt_plan.planning_run").get("run_id")
    except psycopg2.errors.UndefinedTable:  # autocommit: a failed read does not poison the session
        return None


def dashboard(conn) -> dict:
    if not has_plan(conn):
        return {"ready": False}
    data = _json_select(conn, {
        "run": (RUN, True), "kpi_sku": (KPI_SKU, True), "kpi_orders": (KPI_ORDERS, True),
        "kpi_transit": (KPI_TRANSIT, True), "kpi_flags": (KPI_FLAGS, True),
        "byGroup": (BY_GROUP, False), "demandOutlook": (DEMAND_OUTLOOK, False),
        "recommendations": (RECOMMENDATIONS, False), "shipments": (SHIPMENTS, False),
        "inboundByWeek": (INBOUND_BY_WEEK, False), "scorecard": (SCORECARD, False),
        "flags": (FLAGS, False), "skus": (SKUS, False),
    })
    kpi = {}
    for k in ("kpi_sku", "kpi_orders", "kpi_transit", "kpi_flags"):
        kpi.update(data.pop(k) or {})
    return {"ready": True, "run": data.pop("run") or {}, "kpi": kpi, **data}


def sku_detail(conn, item_id: int) -> dict:
    data = _json_select(conn, {
        "plan": (SKU_PLAN, True), "history": (SKU_HISTORY, False), "forecast": (SKU_FORECAST, False),
        "projection": (SKU_PROJECTION, False), "inbound": (SKU_INBOUND, False), "options": (SKU_OPTIONS, False),
        "materials": (SKU_MATERIALS, False), "recommendation": (SKU_RECOMMENDATION, True),
        "flags": (SKU_FLAGS, False),
    }, params={"item": item_id})
    return data if data.get("plan") else {}


def parameters(conn) -> list[dict]:
    return rows(conn, PARAMETERS)


def update_parameters(conn, updates: dict[str, float]) -> list[dict]:
    known = {p["parameter_name"] for p in parameters(conn)}
    unknown = set(updates) - known
    if unknown:
        raise ValueError(f"Unknown parameters: {sorted(unknown)}")
    with conn.cursor() as cur:
        for name, value in updates.items():
            cur.execute("""UPDATE kdapt_plan.planning_parameter SET parameter_value = %s, updated_at = now()
                           WHERE parameter_name = %s""", (float(value), name))
    conn.commit()
    return parameters(conn)
