"""Seed Instructions + verified SQL pairs for the Supply Chain ModelSet.

Usage: python seed_knowledge.py [model_set_id]   (default 5). Idempotent; each SQL
pair is test-run through the engine and skipped if it fails.
"""
import sys
import json
import urllib.request

URL = "http://localhost:3000/api/graphql"
MS = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def gql(query, variables=None):
    req = urllib.request.Request(URL, json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 {"content-type": "application/json", "x-model-set-id": str(MS)})
    with urllib.request.urlopen(req, timeout=300) as r:
        body = json.load(r)
    if body.get("errors"):
        raise RuntimeError(body["errors"][0].get("message"))
    return body["data"]


INSTRUCTIONS = [
    """Supply-chain definitions used by the KDAPT planning engine (tables kdapt_plan_*), always prefer these over re-deriving:
- Stock on hand = kdapt_plan_sku_plan.on_hand_units (sum of sage_warehouse_item.quantity_on_hand across warehouses).
- Stock in transit = purchase order lines with line_status 'Shipped' or 'At Port' (on the water or at port). Stock on order = open PO lines with line_status 'Placed', 'Confirmed' or 'In Production'.
- Weeks of supply / weeks of cover = (on hand + in transit + on order) / average forecast weekly demand for the next 13 weeks = kdapt_plan_sku_plan.weeks_of_cover.""",
    """Shortage, ordering and forecast definitions (KDAPT planning engine):
- Product shortage = a SKU whose projected stock falls below zero within the planning horizon: kdapt_plan_sku_plan.projected_stockout_week is not null; plan_status 'Critical' means it runs out before any new order could arrive, 'At Risk' means the order is already overdue.
- What to order and when = kdapt_plan_order_recommendation (recommended_qty, order_by_date, need_by_date, urgency, recommended_supplier_id).
- Future sales prediction / forecast = kdapt_plan_demand_forecast.forecast_units by week_start (80% range in lower_80_units / upper_80_units).""",
    """Factory (supplier) language: 'factory' and 'supplier' both mean sage_pl_supplier_account. The recommended factory for an order is kdapt_plan_order_recommendation.recommended_supplier_id; the comparison of every approved factory for a SKU, with price, lead time, on-time, quality and raw-material component scores, is kdapt_plan_supplier_option_score (score_rank 1 = best). Factory performance (on-time %, reject rate, raw-material status, risk_level) is kdapt_plan_supplier_scorecard.""",
    """Red flags / supply chain risks are in kdapt_plan_risk_flag (flag_type, severity High/Medium/Low, message, value_at_risk_gbp). When asked about risks or red flags, list from this table ordered by severity (High first) and value_at_risk_gbp descending, and show the message column.""",
    """All money is in GBP (£). For relative-time questions do NOT parse dates from kdapt_plan_planning_parameter. Use kdapt_plan_sku_plan.weeks_until_stockout (0 = runs out this week, 3 = in three weeks; null = no stockout in the horizon), and kdapt_plan_order_recommendation.days_until_order_by (negative = already overdue, 0-7 = order this week). 'Next N weeks' in the forecast = the first N week_start values of kdapt_plan_demand_forecast (the earliest week_start is the current week).""",
]

SQL_PAIRS = [
    ("Which at-risk products would the Sage reorder level have missed?",
     """SELECT item_code, item_name, product_group, plan_status, on_hand_units, sage_reorder_level,
       reorder_point_units, projected_stockout_week, max_shortage_units
FROM kdapt_plan_sku_plan
WHERE plan_status IN ('Critical', 'At Risk') AND sage_reorder_would_trigger = false
ORDER BY projected_stockout_week, max_shortage_units DESC"""),
    ("How much stock is in transit by factory?",
     """SELECT s.supplier_name AS factory, COUNT(DISTINCT l.shipment_id) AS containers,
       SUM(l.quantity_ordered - l.quantity_received) AS units_in_transit,
       SUM((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_gbp) AS value_in_transit_gbp
FROM sage_pop_order_line l
JOIN sage_pop_order o ON o.pop_order_id = l.pop_order_id
JOIN sage_pl_supplier_account s ON s.supplier_id = o.supplier_id
WHERE l.line_status IN ('Shipped', 'At Port')
GROUP BY s.supplier_name
ORDER BY value_in_transit_gbp DESC"""),
    ("What planning parameters and business rules are we using?",
     """SELECT parameter_name, parameter_value, unit, description
FROM kdapt_plan_planning_parameter
WHERE parameter_name <> 'as_of_date_yyyymmdd'
ORDER BY parameter_name"""),
    ("Which SKUs will run out of stock in the next 4 weeks?",
     """SELECT item_code, item_name, product_group, plan_status, on_hand_units, in_transit_units, on_order_units,
       projected_stockout_week, weeks_until_stockout, max_shortage_units, next_inbound_eta
FROM kdapt_plan_sku_plan
WHERE weeks_until_stockout <= 4
ORDER BY weeks_until_stockout, max_shortage_units DESC"""),
    ("Which orders are overdue and must be expedited?",
     """SELECT p.item_code, p.item_name, r.recommended_qty, r.order_by_date, -r.days_until_order_by AS days_overdue,
       r.need_by_date, s.supplier_name AS recommended_factory, r.estimated_cost_gbp
FROM kdapt_plan_order_recommendation r
JOIN kdapt_plan_sku_plan p ON p.item_id = r.item_id
JOIN sage_pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
WHERE r.days_until_order_by < 0
ORDER BY r.days_until_order_by, r.estimated_cost_gbp DESC"""),
    ("Which products are going to run out of stock, and when?",
     """SELECT item_code, item_name, product_group, plan_status, on_hand_units, in_transit_units, on_order_units,
       weeks_of_cover, projected_stockout_week, max_shortage_units
FROM kdapt_plan_sku_plan
WHERE projected_stockout_week IS NOT NULL
ORDER BY projected_stockout_week, max_shortage_units DESC"""),
    ("What do we need to order this week and from which factory?",
     """SELECT p.item_code, p.item_name, r.urgency, r.recommended_qty, r.order_by_date, r.need_by_date,
       s.supplier_name AS recommended_factory, r.estimated_cost_gbp
FROM kdapt_plan_order_recommendation r
JOIN kdapt_plan_sku_plan p ON p.item_id = r.item_id
JOIN sage_pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
WHERE r.urgency IN ('Expedite', 'Order this week')
ORDER BY r.order_by_date, r.estimated_cost_gbp DESC"""),
    ("Show stock on hand versus stock on order by product group",
     """SELECT product_group, SUM(on_hand_units) AS on_hand_units, SUM(in_transit_units) AS in_transit_units,
       SUM(on_order_units) AS on_order_units, SUM(stock_value_gbp) AS stock_value_gbp,
       SUM(open_po_value_gbp) AS open_po_value_gbp
FROM kdapt_plan_sku_plan
GROUP BY product_group
ORDER BY on_hand_units DESC"""),
    ("Which containers are delayed and what is on them?",
     """SELECT sh.container_number, sh.vessel_name, s.supplier_name AS factory, sh.original_eta, sh.current_eta,
       sh.delay_days, sh.delay_reason, COUNT(DISTINCT l.item_id) AS skus,
       SUM((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_gbp) AS value_gbp
FROM sage_pop_shipment sh
JOIN sage_pl_supplier_account s ON s.supplier_id = sh.supplier_id
JOIN sage_pop_order_line l ON l.shipment_id = sh.shipment_id
WHERE sh.shipment_status <> 'Delivered' AND sh.delay_days > 0
GROUP BY sh.container_number, sh.vessel_name, s.supplier_name, sh.original_eta, sh.current_eta, sh.delay_days, sh.delay_reason
ORDER BY sh.delay_days DESC"""),
    ("What is the weeks of supply for each product group?",
     """SELECT product_group,
       ROUND(SUM(on_hand_units + in_transit_units + on_order_units) / NULLIF(SUM(avg_weekly_demand_next_13w), 0), 1) AS weeks_of_supply
FROM kdapt_plan_sku_plan
WHERE lifecycle_status <> 'Discontinued'
GROUP BY product_group
ORDER BY weeks_of_supply"""),
    ("Forecast demand for the next 13 weeks by product group",
     """SELECT p.product_group, f.week_start, SUM(f.forecast_units) AS forecast_units
FROM kdapt_plan_demand_forecast f
JOIN kdapt_plan_sku_plan p ON p.item_id = f.item_id
WHERE f.week_start < (SELECT MIN(week_start) FROM kdapt_plan_demand_forecast) + INTERVAL '91' DAY
GROUP BY p.product_group, f.week_start
ORDER BY p.product_group, f.week_start"""),
    ("Which factories are the riskiest right now?",
     """SELECT supplier_name, country, risk_level, on_time_pct_recent_26w, on_time_pct_12m, on_time_change_pts,
       reject_rate_pct_12m, worst_material_status, delayed_shipments, open_po_value_gbp
FROM kdapt_plan_supplier_scorecard
ORDER BY CASE risk_level WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, on_time_change_pts"""),
    ("What are the biggest supply chain red flags?",
     """SELECT severity, flag_type, message, value_at_risk_gbp
FROM kdapt_plan_risk_flag
ORDER BY CASE severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, value_at_risk_gbp DESC NULLS LAST
LIMIT 25"""),
]

existing = gql("{ instructions { id instruction } sqlPairs { id question } }")
have_q = {p["question"] for p in existing["sqlPairs"]}
have_i = {i["instruction"][:60] for i in existing["instructions"]}
for text in INSTRUCTIONS:
    if text[:60] in have_i:
        continue
    gql("mutation($d: CreateInstructionInput!) { createInstruction(data: $d) { id } }",
        {"d": {"instruction": text, "questions": [], "isDefault": True}})
print(f"instructions: {len(INSTRUCTIONS)} ensured")

for q, sql in SQL_PAIRS:
    try:
        rows = gql("mutation($d: PreviewSQLDataInput!) { previewSql(data: $d) }", {"d": {"sql": sql, "limit": 5}})
        n = len(rows["previewSql"]["data"])
    except RuntimeError as e:
        print(f"  SKIP (sql failed) {q}: {e}")
        continue
    if q not in have_q:
        gql("mutation($d: CreateSqlPairInput!) { createSqlPair(data: $d) { id } }", {"d": {"question": q, "sql": sql}})
    print(f"  ok ({n} sample rows) {q}")
