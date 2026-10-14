"""
Read-side queries for the Supply Chain Control Tower page.

Every function takes an open psycopg2 connection to the demo database and
returns plain JSON-serialisable dicts/lists.
"""

from __future__ import annotations

import datetime as dt
import decimal

from psycopg2.extras import RealDictCursor

URGENCY_ORDER = "CASE r.urgency WHEN 'Expedite' THEN 1 WHEN 'Order this week' THEN 2 " \
                "WHEN 'Order within 2 weeks' THEN 3 ELSE 4 END"
SEVERITY_ORDER = "CASE f.severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END"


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


def has_plan(conn) -> bool:
    return bool(one(conn, """SELECT to_regclass('kdapt_plan.sku_plan') IS NOT NULL AS ok""").get("ok"))


def summary(conn) -> dict:
    run = one(conn, """SELECT run_id, run_at, as_of_date, triggered_by, sku_count, seconds
                       FROM kdapt_plan.planning_run ORDER BY run_id DESC LIMIT 1""")
    kpi = one(conn, """
        SELECT count(*) FILTER (WHERE plan_status = 'Critical')                         AS skus_critical,
               count(*) FILTER (WHERE plan_status = 'At Risk')                          AS skus_at_risk,
               count(*) FILTER (WHERE plan_status = 'Order Now')                        AS skus_order_now,
               count(*) FILTER (WHERE plan_status = 'Excess')                           AS skus_excess,
               count(*) FILTER (WHERE plan_status = 'Healthy')                          AS skus_healthy,
               count(*)                                                                 AS skus_total,
               sum(stock_value_gbp)                                                     AS stock_value_gbp,
               sum(open_po_value_gbp)                                                   AS open_po_value_gbp,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY weeks_of_cover)
                   FILTER (WHERE lifecycle_status <> 'Discontinued' AND avg_weekly_demand_next_13w > 0) AS median_weeks_of_cover,
               100 - sum(forecast_wape_pct * forecast_next_13w) FILTER (WHERE forecast_wape_pct IS NOT NULL)
                     / nullif(sum(forecast_next_13w) FILTER (WHERE forecast_wape_pct IS NOT NULL), 0) AS forecast_accuracy_pct
        FROM kdapt_plan.sku_plan""")
    kpi.update(one(conn, """
        SELECT count(*) FILTER (WHERE urgency IN ('Expedite', 'Order this week'))                    AS orders_due_now,
               coalesce(sum(estimated_cost_gbp) FILTER (WHERE urgency IN ('Expedite', 'Order this week')), 0) AS orders_due_now_value_gbp,
               count(*) FILTER (WHERE urgency = 'Expedite')                                          AS orders_overdue,
               count(*) FILTER (WHERE switch_from_preferred)                                         AS factory_switches
        FROM kdapt_plan.order_recommendation"""))
    kpi.update(one(conn, """
        SELECT coalesce(sum((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_gbp), 0) AS in_transit_value_gbp,
               count(DISTINCT l.shipment_id)                                                          AS containers_in_transit
        FROM sage.pop_order_line l WHERE l.line_status IN ('Shipped', 'At Port')"""))
    kpi.update(one(conn, """
        SELECT count(*) FILTER (WHERE severity = 'High')   AS flags_high,
               count(*) FILTER (WHERE severity = 'Medium') AS flags_medium,
               count(*) FILTER (WHERE severity = 'Low')    AS flags_low
        FROM kdapt_plan.risk_flag"""))
    return {"run": run, "kpi": kpi}


def by_group(conn) -> list[dict]:
    return rows(conn, """
        SELECT p.product_group,
               count(*)                                                      AS skus,
               sum(p.on_hand_units)                                          AS on_hand_units,
               sum(p.in_transit_units)                                       AS in_transit_units,
               sum(p.on_order_units)                                         AS on_order_units,
               sum(p.stock_value_gbp)                                        AS stock_value_gbp,
               sum(p.open_po_value_gbp)                                      AS open_po_value_gbp,
               sum(p.forecast_next_13w)                                      AS forecast_next_13w,
               round(sum(p.on_hand_units + p.in_transit_units + p.on_order_units)
                     / nullif(sum(p.avg_weekly_demand_next_13w), 0), 1)       AS weeks_of_cover,
               count(*) FILTER (WHERE p.plan_status IN ('Critical', 'At Risk')) AS skus_at_risk
        FROM kdapt_plan.sku_plan p
        WHERE p.lifecycle_status <> 'Discontinued'
        GROUP BY 1 ORDER BY sum(p.forecast_next_13w) DESC""")


def demand_outlook(conn) -> list[dict]:
    """Forecast for the horizon vs actuals for the same weeks last year, by product group."""
    return rows(conn, """
        WITH f AS (
            SELECT p.product_group, d.week_start, sum(d.forecast_units) AS forecast_units,
                   sum(d.lower_80_units) AS lower_80_units, sum(d.upper_80_units) AS upper_80_units
            FROM kdapt_plan.demand_forecast d JOIN kdapt_plan.sku_plan p USING (item_id)
            GROUP BY 1, 2),
        ly AS (
            SELECT p.product_group, (h.week_start + 364) AS week_start, sum(h.units) AS last_year_units
            FROM kdapt_plan.sales_history_weekly h JOIN kdapt_plan.sku_plan p USING (item_id)
            GROUP BY 1, 2)
        SELECT f.product_group, f.week_start, f.forecast_units, f.lower_80_units, f.upper_80_units,
               coalesce(ly.last_year_units, 0) AS last_year_units
        FROM f LEFT JOIN ly USING (product_group, week_start)
        ORDER BY 1, 2""")


def recommendations(conn) -> list[dict]:
    return rows(conn, f"""
        SELECT r.item_id, p.item_code, p.item_name, p.product_group, p.abc_class, p.plan_status,
               p.on_hand_units, p.in_transit_units, p.on_order_units, p.weeks_of_cover,
               p.projected_stockout_week, p.max_shortage_units, p.forecast_next_13w,
               r.recommended_qty, r.need_by_date, r.order_by_date, r.urgency, r.unit_price_gbp,
               r.estimated_cost_gbp, r.lead_time_days, r.supplier_score, r.switch_from_preferred, r.action,
               s.supplier_name AS recommended_supplier, ps.supplier_name AS preferred_supplier,
               a.supplier_name AS alternative_supplier, r.alternative_score
        FROM kdapt_plan.order_recommendation r
        JOIN kdapt_plan.sku_plan p USING (item_id)
        JOIN sage.pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
        JOIN sage.pl_supplier_account ps ON ps.supplier_id = r.preferred_supplier_id
        LEFT JOIN sage.pl_supplier_account a ON a.supplier_id = r.alternative_supplier_id
        ORDER BY {URGENCY_ORDER}, r.need_by_date, r.estimated_cost_gbp DESC""")


def shipments(conn) -> list[dict]:
    return rows(conn, """
        SELECT sh.shipment_id, sh.container_number, sh.vessel_name, s.supplier_name, sh.port_of_loading,
               sh.port_of_discharge, sh.original_eta, sh.current_eta, sh.delay_days, sh.delay_reason,
               sh.shipment_status,
               count(l.pop_order_line_id)                                                     AS lines,
               count(DISTINCT l.item_id)                                                      AS skus,
               sum(l.quantity_ordered - l.quantity_received)                                  AS units,
               sum((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_gbp)      AS value_gbp,
               count(DISTINCT l.item_id) FILTER (WHERE p.plan_status IN ('Critical', 'At Risk')) AS skus_at_risk
        FROM sage.pop_shipment sh
        JOIN sage.pl_supplier_account s USING (supplier_id)
        JOIN sage.pop_order_line l ON l.shipment_id = sh.shipment_id AND l.line_status IN ('Shipped', 'At Port')
        LEFT JOIN kdapt_plan.sku_plan p ON p.item_id = l.item_id
        WHERE sh.shipment_status <> 'Delivered'
        GROUP BY sh.shipment_id, s.supplier_name
        ORDER BY sh.delay_days DESC, sh.current_eta""")


def inbound_by_week(conn) -> list[dict]:
    return rows(conn, """
        SELECT date_trunc('week', l.expected_arrival_date)::date AS week_start,
               CASE WHEN l.line_status IN ('Shipped', 'At Port') THEN 'In transit' ELSE 'On order' END AS stage,
               sum((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_gbp) AS value_gbp,
               sum(l.quantity_ordered - l.quantity_received) AS units
        FROM sage.pop_order_line l
        WHERE l.line_status NOT IN ('Received', 'Cancelled')
        GROUP BY 1, 2 ORDER BY 1, 2""")


def scorecard(conn) -> list[dict]:
    return rows(conn, """
        SELECT * FROM kdapt_plan.supplier_scorecard
        ORDER BY CASE risk_level WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, overall_score""")


def flags(conn) -> list[dict]:
    return rows(conn, f"""
        SELECT f.flag_id, f.flag_type, f.severity, f.message, f.item_id, p.item_code, f.supplier_id,
               s.supplier_name, f.shipment_id, f.value_at_risk_gbp, f.detected_on
        FROM kdapt_plan.risk_flag f
        LEFT JOIN kdapt_plan.sku_plan p USING (item_id)
        LEFT JOIN sage.pl_supplier_account s ON s.supplier_id = f.supplier_id
        ORDER BY {SEVERITY_ORDER}, f.value_at_risk_gbp DESC NULLS LAST""")


def skus(conn) -> list[dict]:
    return rows(conn, """
        SELECT item_id, item_code, item_name, product_group, abc_class, lifecycle_status, plan_status,
               on_hand_units, in_transit_units, on_order_units, weeks_of_cover, avg_weekly_demand_next_13w,
               forecast_next_13w, safety_stock_units, reorder_point_units, sage_reorder_level,
               projected_stockout_week, next_inbound_eta, forecast_wape_pct, stock_value_gbp
        FROM kdapt_plan.sku_plan
        ORDER BY CASE plan_status WHEN 'Critical' THEN 1 WHEN 'At Risk' THEN 2 WHEN 'Order Now' THEN 3
                                  WHEN 'Excess' THEN 4 WHEN 'Healthy' THEN 5 ELSE 6 END, forecast_next_13w DESC""")


def dashboard(conn) -> dict:
    if not has_plan(conn):
        return {"ready": False}
    return {
        "ready": True,
        **summary(conn),
        "byGroup": by_group(conn),
        "demandOutlook": demand_outlook(conn),
        "recommendations": recommendations(conn),
        "shipments": shipments(conn),
        "inboundByWeek": inbound_by_week(conn),
        "scorecard": scorecard(conn),
        "flags": flags(conn),
        "skus": skus(conn),
    }


def sku_detail(conn, item_id: int) -> dict:
    plan = one(conn, """
        SELECT p.*, i.carton_quantity, i.standard_cost_gbp, i.selling_price_gbp, i.launch_date,
               ps.supplier_name AS preferred_supplier
        FROM kdapt_plan.sku_plan p JOIN sage.stock_item i USING (item_id)
        JOIN sage.pl_supplier_account ps ON ps.supplier_id = i.primary_supplier_id
        WHERE p.item_id = %s""", (item_id,))
    if not plan:
        return {}
    return {
        "plan": plan,
        "history": rows(conn, """
            SELECT g.week_start::date AS week_start, coalesce(h.units, 0) AS units
            FROM generate_series((SELECT max(week_start) - 7 * 77 FROM kdapt_plan.sales_history_weekly),
                                 (SELECT max(week_start) FROM kdapt_plan.sales_history_weekly), interval '7 day') g(week_start)
            LEFT JOIN kdapt_plan.sales_history_weekly h ON h.item_id = %s AND h.week_start = g.week_start::date
            ORDER BY 1""", (item_id,)),
        "forecast": rows(conn, """SELECT week_start, forecast_units, lower_80_units, upper_80_units, committed_units,
                                          planned_demand_units
                                   FROM kdapt_plan.demand_forecast WHERE item_id = %s ORDER BY week_start""", (item_id,)),
        "projection": rows(conn, """SELECT week_start, opening_units, inbound_units, demand_units, closing_units,
                                           safety_stock_units, is_below_safety, is_stockout
                                    FROM kdapt_plan.projected_stock WHERE item_id = %s ORDER BY week_start""", (item_id,)),
        "inbound": rows(conn, """
            SELECT o.document_no, s.supplier_name, l.line_status, l.quantity_ordered - l.quantity_received AS units,
                   l.unit_buying_price_gbp, l.promised_arrival_date, l.expected_arrival_date,
                   sh.container_number, sh.vessel_name, sh.delay_days, sh.delay_reason
            FROM sage.pop_order_line l JOIN sage.pop_order o USING (pop_order_id)
            JOIN sage.pl_supplier_account s ON s.supplier_id = o.supplier_id
            LEFT JOIN sage.pop_shipment sh ON sh.shipment_id = l.shipment_id
            WHERE l.item_id = %s AND l.line_status NOT IN ('Received', 'Cancelled')
            ORDER BY l.expected_arrival_date""", (item_id,)),
        "options": rows(conn, """
            SELECT o.supplier_id, s.supplier_name, s.country, o.unit_price_gbp, o.minimum_order_quantity,
                   o.lead_time_days, o.is_preferred, o.price_score, o.lead_time_score, o.on_time_score,
                   o.quality_score, o.material_score, o.can_meet_need_date, o.weeks_late_vs_need,
                   o.total_score, o.score_rank, sc.on_time_pct_12m, sc.on_time_pct_recent_26w,
                   sc.reject_rate_pct_12m, sc.worst_material_status, sc.risk_level
            FROM kdapt_plan.supplier_option_score o
            JOIN sage.pl_supplier_account s USING (supplier_id)
            LEFT JOIN kdapt_plan.supplier_scorecard sc USING (supplier_id)
            WHERE o.item_id = %s ORDER BY o.score_rank""", (item_id,)),
        "materials": rows(conn, """
            SELECT rm.name AS material, m.kg_per_unit,
                   (SELECT price_index FROM sage.raw_material_price p WHERE p.material_id = m.material_id
                    ORDER BY price_month DESC LIMIT 1) AS price_index_now,
                   (SELECT price_index FROM sage.raw_material_price p WHERE p.material_id = m.material_id
                    ORDER BY price_month DESC OFFSET 3 LIMIT 1) AS price_index_3m_ago
            FROM sage.stock_item_material m JOIN sage.raw_material rm USING (material_id)
            WHERE m.item_id = %s""", (item_id,)),
        "recommendation": one(conn, """
            SELECT r.*, s.supplier_name AS recommended_supplier, a.supplier_name AS alternative_supplier
            FROM kdapt_plan.order_recommendation r
            JOIN sage.pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
            LEFT JOIN sage.pl_supplier_account a ON a.supplier_id = r.alternative_supplier_id
            WHERE r.item_id = %s""", (item_id,)),
        "flags": rows(conn, """SELECT flag_type, severity, message FROM kdapt_plan.risk_flag f WHERE item_id = %s
                               ORDER BY CASE severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END""", (item_id,)),
    }


def parameters(conn) -> list[dict]:
    return rows(conn, """SELECT parameter_name, parameter_value, unit, description, updated_at
                         FROM kdapt_plan.planning_parameter
                         WHERE parameter_name <> 'as_of_date_yyyymmdd' ORDER BY parameter_name""")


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
