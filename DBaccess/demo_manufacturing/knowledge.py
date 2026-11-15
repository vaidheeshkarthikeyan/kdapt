"""Knowledge for the Manufacturing ModelSet (Ridgeline Flow Systems, Dynamics AX-style).

INSTRUCTIONS   business definitions the AI must follow (stored as default instructions)
SQL_PAIRS      verified question -> SQL examples (each is test-run before it is stored)
DEMO_QUESTIONS the 8-10 minute demo script, in presentation order

SQL uses wren-ui model names (ax_mfg_<table>). Used by DBaccess/build_demo.py.
"""

INSTRUCTIONS = [
    """Manufacturing data follows Dynamics AX 2012 (tables ax_mfg_*). Items: ax_mfg_invent_table (item_type 'BOM' = manufactured finished good, 'Phantom' = subassembly, 'Item' = purchased component; product_family e.g. 'End-Suction Pump', 'Ball Valve'; material e.g. '316 Stainless Steel'). Production orders: ax_mfg_prod_table. Shop-floor feedback per operation: ax_mfg_prod_journal_route. Work centers: ax_mfg_wrk_ctr_table. Vendors: ax_mfg_vend_table. Customers: ax_mfg_cust_table. 'Machine' and 'work center' mean the same thing.""",
    """Production KPIs: a production order is late when finished_date > sched_end (delay_days and delay_reason explain why). Completed orders have prod_status 'Reported as finished' or 'Ended'; open orders are 'Scheduled', 'Released' or 'Started'. Scrap % = SUM(qty_error) / SUM(qty_good + qty_error) * 100 from ax_mfg_prod_journal_route, by trans_date; error_cause explains the scrap. Cost variance = real_cost - est_cost (est_cost is standard cost); actual unit cost = real_cost / qty_good.""",
    """Capacity and OEE: utilization % of a work center for a week = SUM(ax_mfg_prod_journal_route.hours) in that week / ax_mfg_wrk_ctr_capacity.available_hours for that week * 100 (week_start is a Monday). OEE = availability x performance x quality, where availability = 1 - downtime hours (ax_mfg_wrk_ctr_downtime) / available hours, performance = SUM(ax_mfg_prod_journal_route.hours_planned) / SUM(ax_mfg_prod_journal_route.hours), quality = good qty / (good + scrapped qty). Planned future load = setup_hours + run_hours_planned of ax_mfg_prod_route for open production orders. For OEE, utilization and their components ALWAYS use the KPI model ax_mfg_v_work_center_oee_weekly (one row per work center per week).""",
    """Purchasing and quality: vendor on-time delivery % = share of received purchase lines (ax_mfg_purch_line) with received_date <= confirmed_delivery_date; the vendor is on ax_mfg_purch_table.vend_account. Open purchase lines (line_status 'Open order') with confirmed_delivery_date before today are overdue. Casting lots (ax_mfg_vend_purch_lot.invent_batch_id) link receipts, receipt inspections (ax_mfg_invent_quality_order_table, result 'Pass'/'Fail') and machining scrap (ax_mfg_prod_journal_route.invent_batch_id) back to the foundry.""",
    """Sales: customer on-time delivery % = share of shipped sales lines (ax_mfg_sales_line) with shipped_date <= confirmed_ship_date. Revenue = line_amount. Use confirmed_ship_date for 'orders due' and shipped_date for shipments. All money is USD. For relative dates use CURRENT_DATE (e.g. last 8 weeks = date >= CURRENT_DATE - INTERVAL '56' DAY).""",
]

SQL_PAIRS = [
    ("Show scrap rate by work center by week for the last 26 weeks",
     """SELECT DATE_TRUNC('week', j.trans_date) AS week, j.wrk_ctr_id,
       ROUND(100.0 * SUM(j.qty_error) / NULLIF(SUM(j.qty_good + j.qty_error), 0), 2) AS scrap_pct
FROM ax_mfg_prod_journal_route j
WHERE j.trans_date >= CURRENT_DATE - INTERVAL '182' DAY AND j.wrk_ctr_id LIKE 'CNC%'
GROUP BY DATE_TRUNC('week', j.trans_date), j.wrk_ctr_id
ORDER BY week, j.wrk_ctr_id"""),
    ("Which work centers had the most scrap in the last 8 weeks and what caused it?",
     """SELECT j.wrk_ctr_id, j.error_cause, SUM(j.qty_error) AS scrapped_units,
       ROUND(100.0 * SUM(j.qty_error) / NULLIF(SUM(SUM(j.qty_good + j.qty_error)) OVER (PARTITION BY j.wrk_ctr_id), 0), 2) AS scrap_pct_of_wc_output
FROM ax_mfg_prod_journal_route j
WHERE j.trans_date >= CURRENT_DATE - INTERVAL '56' DAY
GROUP BY j.wrk_ctr_id, j.error_cause
HAVING SUM(j.qty_error) > 0
ORDER BY scrapped_units DESC"""),
    ("Which vendor's castings are causing the scrap on CNC-04?",
     """SELECT v.name AS vendor, SUM(j.qty_error) AS scrapped_units, SUM(j.qty_good + j.qty_error) AS machined_units,
       ROUND(100.0 * SUM(j.qty_error) / NULLIF(SUM(j.qty_good + j.qty_error), 0), 2) AS scrap_pct
FROM ax_mfg_prod_journal_route j
JOIN ax_mfg_vend_purch_lot l ON l.invent_batch_id = j.invent_batch_id
JOIN ax_mfg_vend_table v ON v.vend_account = l.vend_account
WHERE j.wrk_ctr_id = 'CNC-04' AND j.trans_date >= CURRENT_DATE - INTERVAL '56' DAY
GROUP BY v.name
ORDER BY scrap_pct DESC"""),
    ("Show work center utilization for the last 12 weeks",
     """SELECT c.wrk_ctr_id, w.name, SUM(c.available_hours) AS available_hours,
       SUM(COALESCE(h.hours, 0)) AS actual_hours,
       ROUND(100 * SUM(COALESCE(h.hours, 0)) / NULLIF(SUM(c.available_hours), 0), 1) AS utilization_pct
FROM ax_mfg_wrk_ctr_capacity c
JOIN ax_mfg_wrk_ctr_table w ON w.wrk_ctr_id = c.wrk_ctr_id
LEFT JOIN (SELECT wrk_ctr_id, DATE_TRUNC('week', trans_date) AS week_start, SUM(hours) AS hours
           FROM ax_mfg_prod_journal_route GROUP BY wrk_ctr_id, DATE_TRUNC('week', trans_date)) h
       ON h.wrk_ctr_id = c.wrk_ctr_id AND h.week_start = c.week_start
WHERE c.week_start >= CURRENT_DATE - INTERVAL '84' DAY AND c.week_start < DATE_TRUNC('week', CURRENT_DATE)
GROUP BY c.wrk_ctr_id, w.name
ORDER BY utilization_pct DESC"""),
    ("What is the OEE by work center for the last 13 weeks?",
     """SELECT wrk_ctr_id, work_center_name,
       ROUND(100 * (1 - SUM(downtime_hours) / SUM(available_hours)), 1) AS availability_pct,
       ROUND(100 * SUM(planned_hours) / NULLIF(SUM(actual_hours), 0), 1) AS performance_pct,
       ROUND(100.0 * SUM(good_qty) / NULLIF(SUM(good_qty + scrap_qty), 0), 1) AS quality_pct,
       ROUND(100 * (1 - SUM(downtime_hours) / SUM(available_hours)) * (SUM(planned_hours) / NULLIF(SUM(actual_hours), 0))
             * (SUM(good_qty) / NULLIF(SUM(good_qty + scrap_qty), 0)), 1) AS oee_pct
FROM ax_mfg_v_work_center_oee_weekly
WHERE week_start >= CURRENT_DATE - INTERVAL '91' DAY AND week_start < DATE_TRUNC('week', CURRENT_DATE)
GROUP BY wrk_ctr_id, work_center_name
ORDER BY oee_pct"""),
    ("Show weekly OEE for CNC-04 over the last 26 weeks",
     """SELECT week_start, availability_pct, performance_pct, quality_pct, oee_pct
FROM ax_mfg_v_work_center_oee_weekly
WHERE wrk_ctr_id = 'CNC-04' AND week_start >= CURRENT_DATE - INTERVAL '182' DAY AND week_start < DATE_TRUNC('week', CURRENT_DATE)
ORDER BY week_start"""),
    ("What are the main reasons production orders finished late, by month?",
     """SELECT DATE_TRUNC('month', finished_date) AS month, delay_reason, COUNT(*) AS late_orders, ROUND(AVG(delay_days), 1) AS avg_days_late
FROM ax_mfg_prod_table
WHERE finished_date > sched_end AND finished_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY DATE_TRUNC('month', finished_date), delay_reason
ORDER BY month, late_orders DESC"""),
    ("What percentage of production orders finished late each month?",
     """SELECT DATE_TRUNC('month', finished_date) AS month, COUNT(*) AS completed_orders,
       ROUND(100.0 * SUM(CASE WHEN finished_date > sched_end THEN 1 ELSE 0 END) / COUNT(*), 1) AS late_pct
FROM ax_mfg_prod_table
WHERE finished_date IS NOT NULL AND finished_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY DATE_TRUNC('month', finished_date)
ORDER BY month"""),
    ("Which vendors are getting worse at delivering on time?",
     """SELECT v.name AS vendor, v.vend_group,
       ROUND(100.0 * AVG(CASE WHEN l.received_date <= l.confirmed_delivery_date THEN 1 ELSE 0 END)
             FILTER (WHERE l.confirmed_delivery_date >= CURRENT_DATE - INTERVAL '112' DAY), 1) AS on_time_pct_last_16_weeks,
       ROUND(100.0 * AVG(CASE WHEN l.received_date <= l.confirmed_delivery_date THEN 1 ELSE 0 END)
             FILTER (WHERE l.confirmed_delivery_date < CURRENT_DATE - INTERVAL '112' DAY
                       AND l.confirmed_delivery_date >= CURRENT_DATE - INTERVAL '476' DAY), 1) AS on_time_pct_prior_year
FROM ax_mfg_purch_line l
JOIN ax_mfg_purch_table h ON h.purch_id = l.purch_id
JOIN ax_mfg_vend_table v ON v.vend_account = h.vend_account
WHERE l.received_date IS NOT NULL
GROUP BY v.name, v.vend_group
ORDER BY on_time_pct_last_16_weeks"""),
    ("Which purchase order lines are overdue from vendors?",
     """SELECT v.name AS vendor, l.item_id, i.item_name, l.qty_ordered, l.confirmed_delivery_date,
       CURRENT_DATE - l.confirmed_delivery_date AS days_overdue, l.prod_id AS for_production_order
FROM ax_mfg_purch_line l
JOIN ax_mfg_purch_table h ON h.purch_id = l.purch_id
JOIN ax_mfg_vend_table v ON v.vend_account = h.vend_account
JOIN ax_mfg_invent_table i ON i.item_id = l.item_id
WHERE l.line_status = 'Open order' AND l.confirmed_delivery_date < CURRENT_DATE
ORDER BY days_overdue DESC"""),
    ("Show receipt inspection failure rate by vendor by month",
     """SELECT DATE_TRUNC('month', q.test_date) AS month, v.name AS vendor, COUNT(*) AS inspections,
       ROUND(100.0 * SUM(CASE WHEN q.result = 'Fail' THEN 1 ELSE 0 END) / COUNT(*), 1) AS fail_pct
FROM ax_mfg_invent_quality_order_table q
JOIN ax_mfg_vend_table v ON v.vend_account = q.vend_account
WHERE q.test_group = 'Receipt inspection' AND q.test_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY DATE_TRUNC('month', q.test_date), v.name
ORDER BY month, vendor"""),
    ("Show standard versus actual cost for 316 stainless steel products by month",
     """SELECT DATE_TRUNC('month', p.finished_date) AS month, SUM(p.est_cost) AS standard_cost_usd,
       SUM(p.real_cost) AS actual_cost_usd, SUM(p.real_cost - p.est_cost) AS variance_usd,
       ROUND(100 * SUM(p.real_cost - p.est_cost) / NULLIF(SUM(p.est_cost), 0), 1) AS variance_pct
FROM ax_mfg_prod_table p
JOIN ax_mfg_invent_table i ON i.item_id = p.item_id
WHERE i.material = '316 Stainless Steel' AND p.finished_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY DATE_TRUNC('month', p.finished_date)
ORDER BY month"""),
    ("How has the 316 stainless steel price changed over the last 18 months?",
     """SELECT price_month, price_per_lb, index_value
FROM ax_mfg_material_price_index
WHERE material_code = 'SS316' AND price_month >= CURRENT_DATE - INTERVAL '18' MONTH
ORDER BY price_month"""),
    ("What was our on-time delivery to customers by month?",
     """SELECT DATE_TRUNC('month', shipped_date) AS month, COUNT(*) AS lines_shipped,
       ROUND(100.0 * SUM(CASE WHEN shipped_date <= confirmed_ship_date THEN 1 ELSE 0 END) / COUNT(*), 1) AS on_time_pct
FROM ax_mfg_sales_line
WHERE shipped_date IS NOT NULL AND shipped_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY DATE_TRUNC('month', shipped_date)
ORDER BY month"""),
    ("Which customers ordered more in the last 8 weeks than in the 8 weeks before?",
     """SELECT c.name AS customer, c.cust_group,
       SUM(l.qty_ordered) FILTER (WHERE l.confirmed_ship_date >= CURRENT_DATE - INTERVAL '56' DAY AND l.confirmed_ship_date < CURRENT_DATE) AS units_last_8_weeks,
       SUM(l.qty_ordered) FILTER (WHERE l.confirmed_ship_date >= CURRENT_DATE - INTERVAL '112' DAY AND l.confirmed_ship_date < CURRENT_DATE - INTERVAL '56' DAY) AS units_prior_8_weeks
FROM ax_mfg_sales_line l
JOIN ax_mfg_sales_table h ON h.sales_id = l.sales_id
JOIN ax_mfg_cust_table c ON c.cust_account = h.cust_account
GROUP BY c.name, c.cust_group
ORDER BY units_last_8_weeks DESC NULLS LAST"""),
    ("What is the planned load on each work center for the next 8 weeks compared with capacity?",
     """SELECT r.wrk_ctr_id, DATE_TRUNC('week', r.from_date) AS week,
       ROUND(SUM(r.setup_hours + r.run_hours_planned), 1) AS planned_hours, MAX(c.available_hours) AS available_hours,
       ROUND(100 * SUM(r.setup_hours + r.run_hours_planned) / NULLIF(MAX(c.available_hours), 0), 1) AS load_pct
FROM ax_mfg_prod_route r
JOIN ax_mfg_prod_table p ON p.prod_id = r.prod_id
JOIN ax_mfg_wrk_ctr_capacity c ON c.wrk_ctr_id = r.wrk_ctr_id AND c.week_start = DATE_TRUNC('week', r.from_date)
WHERE p.prod_status IN ('Scheduled', 'Released', 'Started') AND r.from_date >= DATE_TRUNC('week', CURRENT_DATE)
  AND r.from_date < CURRENT_DATE + INTERVAL '56' DAY
GROUP BY r.wrk_ctr_id, DATE_TRUNC('week', r.from_date)
ORDER BY r.wrk_ctr_id, week"""),
    ("Gross margin by product family for the last 12 months",
     """SELECT i.product_family, SUM(l.line_amount) AS revenue_usd,
       SUM(l.line_amount - l.qty_ordered * i.std_cost) AS gross_margin_usd,
       ROUND(100 * SUM(l.line_amount - l.qty_ordered * i.std_cost) / NULLIF(SUM(l.line_amount), 0), 1) AS margin_pct
FROM ax_mfg_sales_line l
JOIN ax_mfg_invent_table i ON i.item_id = l.item_id
WHERE l.shipped_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY i.product_family
ORDER BY revenue_usd DESC"""),
]

# 8-10 minute demo: customer service -> why late -> bottleneck -> quality ->
# root cause in the supply base -> OEE -> cost pressure -> demand -> outlook.
DEMO_QUESTIONS = [
    "What was our on-time delivery to customers by month?",
    "What are the main reasons production orders finished late, by month?",
    "Show work center utilization for the last 12 weeks",
    "Show scrap rate by work center by week for the last 26 weeks",
    "Which vendor's castings are causing the scrap on CNC-04?",
    "Which vendors are getting worse at delivering on time?",
    "What is the OEE by work center for the last 13 weeks?",
    "Show standard versus actual cost for 316 stainless steel products by month",
    "Which customers ordered more in the last 8 weeks than in the 8 weeks before?",
    "What is the planned load on each work center for the next 8 weeks compared with capacity?",
]

# Graded question set (easy / medium / complex). Each has a reference query
# (plain Postgres on the demo schema) that build_demo.py --steps threads uses
# to check the AI's answer: "keys" = reference columns that identify a row
# (alternatives in one tuple), "ordered" = the order is part of the answer
# (rankings). Spares replace a question that the AI does not answer correctly.
GRADED_QUESTIONS = [
    dict(level="easy", q="How many production orders are open right now in each status?",
         ref="""SELECT prod_status, COUNT(*) AS orders FROM ax_mfg.prod_table
WHERE prod_status IN ('Scheduled', 'Released', 'Started') GROUP BY prod_status""",
         keys=[("prod_status",)]),
    dict(level="easy", q="What was the total revenue from shipped sales in each month this year?",
         ref="""SELECT DATE_TRUNC('month', shipped_date)::date AS month, SUM(line_amount) AS revenue
FROM ax_mfg.sales_line WHERE shipped_date >= DATE_TRUNC('year', CURRENT_DATE) GROUP BY 1""",
         keys=[("month",)]),
    dict(level="easy", q="How many work centers are in each work center group, and what is their total weekly capacity in hours?",
         ref="""SELECT wrk_ctr_group, COUNT(*) AS work_centers, SUM(capacity_hours_per_week) AS weekly_hours
FROM ax_mfg.wrk_ctr_table GROUP BY wrk_ctr_group""",
         keys=[("wrk_ctr_group",)]),
    dict(level="medium", q="What is the scrap rate by work center over the last 8 weeks?",
         ref="""SELECT wrk_ctr_id, 100.0 * SUM(qty_error) / NULLIF(SUM(qty_good + qty_error), 0) AS scrap_pct
FROM ax_mfg.prod_journal_route WHERE trans_date >= CURRENT_DATE - 56 GROUP BY wrk_ctr_id""",
         keys=[("wrk_ctr_id",)]),
    dict(level="medium", q="What is the receipt inspection failure rate by vendor over the last 90 days?",
         ref="""SELECT v.vend_account, v.name,
       100.0 * SUM(CASE WHEN q.result = 'Fail' THEN 1 ELSE 0 END) / COUNT(*) AS fail_pct
FROM ax_mfg.invent_quality_order_table q JOIN ax_mfg.vend_table v ON v.vend_account = q.vend_account
WHERE q.test_group = 'Receipt inspection' AND q.test_date >= CURRENT_DATE - 90
GROUP BY v.vend_account, v.name""",
         keys=[("vend_account", "name")]),
    dict(level="medium", q="What is the customer on-time delivery rate by customer group for sales lines shipped in the last 90 days?",
         ref="""SELECT c.cust_group,
       100.0 * SUM(CASE WHEN l.shipped_date <= l.confirmed_ship_date THEN 1 ELSE 0 END) / COUNT(*) AS on_time_pct
FROM ax_mfg.sales_line l JOIN ax_mfg.sales_table h ON h.sales_id = l.sales_id
JOIN ax_mfg.cust_table c ON c.cust_account = h.cust_account
WHERE l.shipped_date >= CURRENT_DATE - 90 GROUP BY c.cust_group""",
         keys=[("cust_group",)]),
    dict(level="medium", q="Which 10 items had the biggest cost overrun (actual cost minus estimated cost) on production orders finished in the last 90 days?",
         ref="""SELECT p.item_id, i.item_name, SUM(p.real_cost - p.est_cost) AS overrun
FROM ax_mfg.prod_table p JOIN ax_mfg.invent_table i ON i.item_id = p.item_id
WHERE p.finished_date >= CURRENT_DATE - 90
GROUP BY p.item_id, i.item_name ORDER BY overrun DESC LIMIT 10""",
         keys=[("item_id", "item_name")], ordered=True),
    dict(level="complex", q="Compare each work center's scrap rate in the last 8 weeks with the 8 weeks before that, and show the change in percentage points",
         ref="""SELECT wrk_ctr_id,
       100.0 * SUM(qty_error) FILTER (WHERE trans_date >= CURRENT_DATE - 56)
             / NULLIF(SUM(qty_good + qty_error) FILTER (WHERE trans_date >= CURRENT_DATE - 56), 0) AS last_8w,
       100.0 * SUM(qty_error) FILTER (WHERE trans_date < CURRENT_DATE - 56)
             / NULLIF(SUM(qty_good + qty_error) FILTER (WHERE trans_date < CURRENT_DATE - 56), 0) AS prior_8w
FROM ax_mfg.prod_journal_route WHERE trans_date >= CURRENT_DATE - 112 GROUP BY wrk_ctr_id""",
         keys=[("wrk_ctr_id",)]),
    dict(level="complex", q="For each vendor, what were the on-time delivery rate of purchase lines received in the last 180 days and the receipt inspection failure rate over the same 180 days?",
         ref="""WITH d AS (SELECT h.vend_account,
         100.0 * AVG(CASE WHEN l.received_date <= l.confirmed_delivery_date THEN 1 ELSE 0 END) AS on_time_pct
  FROM ax_mfg.purch_line l JOIN ax_mfg.purch_table h ON h.purch_id = l.purch_id
  WHERE l.received_date >= CURRENT_DATE - 180 GROUP BY h.vend_account),
q AS (SELECT vend_account, 100.0 * AVG(CASE WHEN result = 'Fail' THEN 1 ELSE 0 END) AS fail_pct
  FROM ax_mfg.invent_quality_order_table
  WHERE test_group = 'Receipt inspection' AND test_date >= CURRENT_DATE - 180 GROUP BY vend_account)
SELECT v.vend_account, v.name, d.on_time_pct, q.fail_pct
FROM ax_mfg.vend_table v JOIN d ON d.vend_account = v.vend_account
LEFT JOIN q ON q.vend_account = v.vend_account""",
         keys=[("vend_account", "name")]),
    dict(level="complex", q="Which items have more open sales order quantity due to ship in the next 4 weeks than available stock (physical inventory minus reserved), and what is the shortfall for each?",
         ref="""SELECT l.item_id, SUM(l.qty_ordered) - MAX(s.physical_inventory - s.reserved_physical) AS shortfall
FROM ax_mfg.sales_line l JOIN ax_mfg.invent_sum s ON s.item_id = l.item_id
WHERE l.line_status = 'Open order' AND l.confirmed_ship_date >= CURRENT_DATE AND l.confirmed_ship_date < CURRENT_DATE + 28
GROUP BY l.item_id HAVING SUM(l.qty_ordered) > MAX(s.physical_inventory - s.reserved_physical)""",
         keys=[("item_id",)]),
    # spares
    dict(level="easy", spare=True, q="Which 10 items have the highest standard cost?",
         ref="""SELECT item_id, item_name, std_cost FROM ax_mfg.invent_table ORDER BY std_cost DESC, item_id LIMIT 10""",
         keys=[("item_id", "item_name")]),
    dict(level="medium", spare=True, q="What were the total downtime hours by reason over the last 13 weeks?",
         ref="""SELECT reason, SUM(hours) AS hours FROM ax_mfg.wrk_ctr_downtime
WHERE start_date >= CURRENT_DATE - 91 GROUP BY reason""",
         keys=[("reason",)]),
    dict(level="complex", spare=True, q="For each product family, what was the gross margin percentage on sales shipped in the last 12 months compared with the 12 months before that?",
         ref="""SELECT i.product_family,
       100 * SUM(l.line_amount - l.qty_ordered * i.std_cost) FILTER (WHERE l.shipped_date >= CURRENT_DATE - INTERVAL '12 months')
           / NULLIF(SUM(l.line_amount) FILTER (WHERE l.shipped_date >= CURRENT_DATE - INTERVAL '12 months'), 0) AS margin_last_12m,
       100 * SUM(l.line_amount - l.qty_ordered * i.std_cost) FILTER (WHERE l.shipped_date < CURRENT_DATE - INTERVAL '12 months')
           / NULLIF(SUM(l.line_amount) FILTER (WHERE l.shipped_date < CURRENT_DATE - INTERVAL '12 months'), 0) AS margin_prior_12m
FROM ax_mfg.sales_line l JOIN ax_mfg.invent_table i ON i.item_id = l.item_id
WHERE l.shipped_date >= CURRENT_DATE - INTERVAL '24 months' GROUP BY i.product_family""",
         keys=[("product_family",)]),
]

# Forecast threads: (question, frequency, periods). Each answer is one date column
# and one number per complete period; build_demo.py --steps threads saves the thread
# and runs the Forecast tab on it (MS = monthly, W = weekly, D = daily).
FORECAST_QUESTIONS = [
    ("Show total shipped sales revenue for each complete month over the last 24 months, excluding the current month", "MS", 6),
    ("Show total good units produced per week for each of the last 100 complete weeks", "W", 12),
]
