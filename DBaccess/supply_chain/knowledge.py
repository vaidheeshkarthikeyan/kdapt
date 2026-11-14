"""Knowledge for the Wholesale ModelSet (Harbor & Hearth Home Goods, Sage-style).

INSTRUCTIONS  business definitions the AI must follow (stored as default instructions)
SQL_PAIRS     verified question -> SQL examples (each is test-run before it is stored)
DEMO_QUESTIONS the 8-10 minute demo script, in presentation order

SQL uses wren-ui model names (<schema>_<table>). Used by DBaccess/build_demo.py.
"""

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
    """Red flags / supply chain risks are in kdapt_plan_risk_flag (flag_type, severity High/Medium/Low, message, value_at_risk_usd). When asked about risks or red flags, list from this table ordered by severity (High first) and value_at_risk_usd descending, and show the message column.""",
    """All money is in USD ($). For relative-time questions do NOT parse dates from kdapt_plan_planning_parameter. Use kdapt_plan_sku_plan.weeks_until_stockout (0 = runs out this week, 3 = in three weeks; null = no stockout in the horizon), and kdapt_plan_order_recommendation.days_until_order_by (negative = already overdue, 0-7 = order this week). 'Next N weeks' in the forecast = the first N week_start values of kdapt_plan_demand_forecast (the earliest week_start is the current week).""",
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
       SUM((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_usd) AS value_in_transit_usd
FROM sage_pop_order_line l
JOIN sage_pop_order o ON o.pop_order_id = l.pop_order_id
JOIN sage_pl_supplier_account s ON s.supplier_id = o.supplier_id
WHERE l.line_status IN ('Shipped', 'At Port')
GROUP BY s.supplier_name
ORDER BY value_in_transit_usd DESC"""),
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
       r.need_by_date, s.supplier_name AS recommended_factory, r.estimated_cost_usd
FROM kdapt_plan_order_recommendation r
JOIN kdapt_plan_sku_plan p ON p.item_id = r.item_id
JOIN sage_pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
WHERE r.days_until_order_by < 0
ORDER BY r.days_until_order_by, r.estimated_cost_usd DESC"""),
    ("Which products are going to run out of stock, and when?",
     """SELECT item_code, item_name, product_group, plan_status, on_hand_units, in_transit_units, on_order_units,
       weeks_of_cover, projected_stockout_week, max_shortage_units
FROM kdapt_plan_sku_plan
WHERE projected_stockout_week IS NOT NULL
ORDER BY projected_stockout_week, max_shortage_units DESC"""),
    ("What do we need to order this week and from which factory?",
     """SELECT p.item_code, p.item_name, r.urgency, r.recommended_qty, r.order_by_date, r.need_by_date,
       s.supplier_name AS recommended_factory, r.estimated_cost_usd
FROM kdapt_plan_order_recommendation r
JOIN kdapt_plan_sku_plan p ON p.item_id = r.item_id
JOIN sage_pl_supplier_account s ON s.supplier_id = r.recommended_supplier_id
WHERE r.urgency IN ('Expedite', 'Order this week')
ORDER BY r.order_by_date, r.estimated_cost_usd DESC"""),
    ("Show stock on hand versus stock on order by product group",
     """SELECT product_group, SUM(on_hand_units) AS on_hand_units, SUM(in_transit_units) AS in_transit_units,
       SUM(on_order_units) AS on_order_units, SUM(stock_value_usd) AS stock_value_usd,
       SUM(open_po_value_usd) AS open_po_value_usd
FROM kdapt_plan_sku_plan
GROUP BY product_group
ORDER BY on_hand_units DESC"""),
    ("Which containers are delayed and what is on them?",
     """SELECT sh.container_number, sh.vessel_name, s.supplier_name AS factory, sh.original_eta, sh.current_eta,
       sh.delay_days, sh.delay_reason, COUNT(DISTINCT l.item_id) AS skus,
       SUM((l.quantity_ordered - l.quantity_received) * l.unit_buying_price_usd) AS value_usd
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
       reject_rate_pct_12m, worst_material_status, delayed_shipments, open_po_value_usd
FROM kdapt_plan_supplier_scorecard
ORDER BY CASE risk_level WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, on_time_change_pts"""),
    ("What are the biggest supply chain red flags?",
     """SELECT severity, flag_type, message, value_at_risk_usd
FROM kdapt_plan_risk_flag
ORDER BY CASE severity WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, value_at_risk_usd DESC NULLS LAST
LIMIT 25"""),
]

INSTRUCTIONS += [
    """Receivables (sales ledger) definitions: invoices and payments are in sage_sl_transaction (transaction_type 'Invoice' or 'Payment'). Open receivables = SUM(outstanding_usd) of invoices. An invoice is overdue when outstanding_usd > 0 AND due_date < CURRENT_DATE; days overdue = CURRENT_DATE - due_date. Aging buckets: Not yet due, 1-30, 31-60, 61-90, 90+ days overdue. Days to pay = paid_date - transaction_date; days paid late = paid_date - due_date. Customers on credit hold have sage_sl_customer_account.account_on_hold = true.""",
    """Sales and margin definitions: shipped sales = sage_sop_order_line with line_status 'Despatched' (despatch_date is the ship date); revenue = line_total_usd. Gross margin = revenue - quantity_despatched * sage_stock_item.standard_cost_usd; margin % = gross margin / revenue * 100. Use despatch_date for time filters on sales.""",
    """Weekly year-over-year comparisons: week_start in kdapt_plan_sales_history_weekly and kdapt_plan_demand_forecast is always a Monday, so the same week last year is week_start - 364 days (52 weeks), never week_start - INTERVAL '1' YEAR (that lands on a different weekday and matches nothing). Actual weekly sales history is kdapt_plan_sales_history_weekly.units.""",
]

SQL_PAIRS += [
    ("Show receivables aging by customer",
     """SELECT c.customer_name, c.account_on_hold,
       SUM(t.outstanding_usd) FILTER (WHERE t.due_date >= CURRENT_DATE) AS not_yet_due_usd,
       SUM(t.outstanding_usd) FILTER (WHERE CURRENT_DATE - t.due_date BETWEEN 1 AND 30) AS overdue_1_30_usd,
       SUM(t.outstanding_usd) FILTER (WHERE CURRENT_DATE - t.due_date BETWEEN 31 AND 60) AS overdue_31_60_usd,
       SUM(t.outstanding_usd) FILTER (WHERE CURRENT_DATE - t.due_date BETWEEN 61 AND 90) AS overdue_61_90_usd,
       SUM(t.outstanding_usd) FILTER (WHERE CURRENT_DATE - t.due_date > 90) AS overdue_90_plus_usd,
       SUM(t.outstanding_usd) AS total_open_usd
FROM sage_sl_transaction t
JOIN sage_sl_customer_account c ON c.customer_id = t.customer_id
WHERE t.transaction_type = 'Invoice' AND t.outstanding_usd > 0
GROUP BY c.customer_name, c.account_on_hold
ORDER BY total_open_usd DESC"""),
    ("Which customers have overdue invoices and how much is overdue?",
     """SELECT c.customer_name, c.credit_limit_usd, c.account_on_hold, COUNT(*) AS overdue_invoices,
       SUM(t.outstanding_usd) AS overdue_usd, MAX(CURRENT_DATE - t.due_date) AS oldest_days_overdue
FROM sage_sl_transaction t
JOIN sage_sl_customer_account c ON c.customer_id = t.customer_id
WHERE t.transaction_type = 'Invoice' AND t.outstanding_usd > 0 AND t.due_date < CURRENT_DATE
GROUP BY c.customer_name, c.credit_limit_usd, c.account_on_hold
ORDER BY overdue_usd DESC"""),
    ("How many days late has each customer been paying, by month?",
     """SELECT c.customer_name, DATE_TRUNC('month', t.transaction_date) AS invoice_month,
       ROUND(AVG(t.paid_date - t.due_date), 1) AS avg_days_paid_late, COUNT(*) AS invoices_paid
FROM sage_sl_transaction t
JOIN sage_sl_customer_account c ON c.customer_id = t.customer_id
WHERE t.transaction_type = 'Invoice' AND t.paid_date IS NOT NULL
  AND t.transaction_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY c.customer_name, DATE_TRUNC('month', t.transaction_date)
ORDER BY c.customer_name, invoice_month"""),
    ("Which customers are on credit hold and why?",
     """SELECT c.customer_name, c.channel, c.credit_limit_usd, SUM(t.outstanding_usd) AS open_balance_usd,
       SUM(t.outstanding_usd) FILTER (WHERE t.due_date < CURRENT_DATE - 60) AS over_60_days_usd
FROM sage_sl_customer_account c
JOIN sage_sl_transaction t ON t.customer_id = c.customer_id AND t.transaction_type = 'Invoice'
WHERE c.account_on_hold = true
GROUP BY c.customer_name, c.channel, c.credit_limit_usd"""),
    ("What is the gross margin by customer over the last 12 months?",
     """SELECT c.customer_name, c.channel, SUM(l.line_total_usd) AS revenue_usd,
       SUM(l.line_total_usd - l.quantity_despatched * i.standard_cost_usd) AS gross_margin_usd,
       ROUND(100 * SUM(l.line_total_usd - l.quantity_despatched * i.standard_cost_usd) / NULLIF(SUM(l.line_total_usd), 0), 1) AS margin_pct
FROM sage_sop_order_line l
JOIN sage_sop_order o ON o.sop_order_id = l.sop_order_id
JOIN sage_sl_customer_account c ON c.customer_id = o.customer_id
JOIN sage_stock_item i ON i.item_id = l.item_id
WHERE l.line_status = 'Despatched' AND l.despatch_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY c.customer_name, c.channel
ORDER BY revenue_usd DESC"""),
    ("Monthly sales revenue by product group for the last 2 years",
     """SELECT DATE_TRUNC('month', l.despatch_date) AS month, g.name AS product_group, SUM(l.line_total_usd) AS revenue_usd
FROM sage_sop_order_line l
JOIN sage_stock_item i ON i.item_id = l.item_id
JOIN sage_product_group g ON g.product_group_id = i.product_group_id
WHERE l.line_status = 'Despatched' AND l.despatch_date >= CURRENT_DATE - INTERVAL '24' MONTH
GROUP BY DATE_TRUNC('month', l.despatch_date), g.name
ORDER BY month, product_group"""),
    ("How has the polypropylene price moved over the last 12 months?",
     """SELECT m.name AS material, p.price_month, p.price_usd_per_kg, p.price_index
FROM sage_raw_material_price p
JOIN sage_raw_material m ON m.material_id = p.material_id
WHERE m.code = 'PP' AND p.price_month >= CURRENT_DATE - INTERVAL '12' MONTH
ORDER BY p.price_month"""),
    ("Compare the demand forecast for the next 13 weeks with actual sales in the same weeks last year, by product group",
     """WITH weeks AS (SELECT DISTINCT week_start FROM kdapt_plan_demand_forecast ORDER BY week_start LIMIT 13),
     fc AS (SELECT p.product_group, SUM(f.forecast_units) AS forecast_units
            FROM kdapt_plan_demand_forecast f
            JOIN weeks w ON w.week_start = f.week_start
            JOIN kdapt_plan_sku_plan p ON p.item_id = f.item_id
            GROUP BY p.product_group),
     ly AS (SELECT p.product_group, SUM(s.units) AS last_year_units
            FROM kdapt_plan_sales_history_weekly s
            JOIN weeks w ON s.week_start = w.week_start - INTERVAL '364' DAY
            JOIN kdapt_plan_sku_plan p ON p.item_id = s.item_id
            GROUP BY p.product_group)
SELECT fc.product_group, ROUND(fc.forecast_units) AS forecast_units_next_13w, ly.last_year_units AS sales_units_same_weeks_last_year,
       ROUND(100.0 * (fc.forecast_units - ly.last_year_units) / NULLIF(ly.last_year_units, 0), 1) AS change_pct
FROM fc LEFT JOIN ly ON ly.product_group = fc.product_group
ORDER BY fc.product_group"""),
]

# 8-10 minute demo: risks -> shortages -> what to order -> logistics ->
# supplier performance -> forecast -> cost pressure -> cash (receivables).
DEMO_QUESTIONS = [
    "What are the biggest supply chain red flags?",
    "Which Christmas products are going to stock out within the next 3 weeks?",
    "What do we need to order this week and from which factory?",
    "Which containers are delayed and what is on them?",
    "Which factory is getting worse at delivering on time?",
    "Forecast demand for the next 13 weeks by product group",
    "How has the polypropylene price moved over the last 12 months?",
    "Show stock on hand versus stock on order by product group",
    "Which customers have overdue invoices and how much is overdue?",
    "What is the gross margin by customer over the last 12 months?",
]

# Graded question set (easy / medium / complex). build_demo.py --steps threads
# asks each one like a user would and saves the answered thread in the ModelSet,
# so they appear in the sidebar ready to open.
THREAD_QUESTIONS = [
    ("easy", "How many active products do we have in each product group?"),
    ("easy", "What were total sales by month for the last 12 months?"),
    ("easy", "List our suppliers by country with their production and transit lead times"),
    ("medium", "Who are our top 10 customers by sales this year, and what share of total sales does each represent?"),
    ("medium", "What is the receiving reject rate by supplier over the last 6 months?"),
    ("medium", "Show stock on hand and stock value by warehouse and product group"),
    ("medium", "How many open order lines are past their promised delivery date, by customer channel, and what is their value?"),
    ("complex", "Compare the demand forecast for the next 13 weeks with actual sales in the same weeks last year, by product group"),
    ("complex", "Show receivables aging by customer: current, 1-30, 31-60, 61-90 and over 90 days overdue"),
    ("complex", "Which SKUs have a recommended supplier different from their preferred supplier, and what is the cost difference of switching?"),
]

# Forecast threads: (question, frequency, periods). Each answer is one date column
# and one number per complete period; build_demo.py --steps threads saves the thread
# and runs the Forecast tab on it (MS = monthly, W = weekly, D = daily).
FORECAST_QUESTIONS = [
    ("Show total units sold per week from the weekly sales history, for all complete weeks", "W", 13),
    ("Show despatched sales revenue for each complete month over the last 3 years, excluding the current month", "MS", 6),
]
