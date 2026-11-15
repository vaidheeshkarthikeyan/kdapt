"""Knowledge for the Retail ModelSet (Northloom Apparel, SAP Business One-style).

INSTRUCTIONS   business definitions the AI must follow (stored as default instructions)
SQL_PAIRS      verified question -> SQL examples (each is test-run before it is stored)
DEMO_QUESTIONS the 8-10 minute demo script, in presentation order

SQL uses wren-ui model names (sapb1_retail_<table>). Used by DBaccess/build_demo.py.
"""

INSTRUCTIONS = [
    """Retail data follows SAP Business One (tables sapb1_retail_*): oinv = sales transactions (one row per store basket or web order, u_channel 'Store' or 'Online', u_whscode = store), inv1 = sales lines, orin/rin1 = customer returns (rin1.baseentry/baseline = original invoice line), oitm = items (one row per style + color + size; u_style = style name, itmsgrpcod -> oitb.itmsgrpnam = category such as Knitwear or Denim, u_season = collection), owhs = stores, webstore (WEB01) and distribution center (DC01) with u_city, u_state, u_region, oitw = stock per item per warehouse, ocrd = customers (loyalty members have cardcode starting with 'M') and vendors, opor/por1 = purchase orders, opdn/pdn1 = goods received.""",
    """Sales metrics: net sales = SUM(inv1.linetotal); units = SUM(inv1.quantity); transactions = COUNT of oinv; average basket value = SUM(oinv.doctotal) / COUNT(oinv.docentry); gross margin = SUM(inv1.linetotal - inv1.quantity * inv1.grossbuypr), margin % = gross margin / net sales * 100. A line is sold at full price when u_markdown_pct = 0 and u_promo_code IS NULL. Use oinv.docdate for dates. Comparable (comp) sales growth compares the same date range one year earlier (dates minus 364 days). The Austin store is whscode 'ATX01'.""",
    """Inventory metrics: stock on hand = SUM(oitw.onhand) (stores have owhs.u_store_type = 'Store'; WEB01 = online, DC01 = distribution center). Sell-through % of a collection or style = (units sold - units returned) / units received (pdn1.quantity) * 100. Planned sell-through and planned units are in kd_otb_plan by u_season and itmsgrpcod. Current collections are items whose u_launch_date is within the last 12 months and not in the future. Units on order = oitw.onorder (open purchase orders, DC01).""",
    """Returns and promotions: return rate % = returned units (rin1.quantity) / sold units (inv1.quantity) * 100, matched through rin1.baseentry = inv1.docentry AND rin1.baseline = inv1.linenum; rin1.u_return_reason gives the reason. Promotions are in kd_promo (start_date, end_date, discount_pct, eligibility); inv1.u_promo_code marks lines sold on a promotion. Basic tees and tanks are oitm.u_basic = true. Markdown history per style is in kd_markdown.""",
    """Loyalty: loyalty members are customers whose cardcode starts with 'M' (ocrd.u_loyalty_tier Silver/Gold/Platinum); 'C-WALKIN' (store) and 'C-WEBGUEST' (online) are anonymous shoppers. All money is USD. For relative dates use CURRENT_DATE (last 13 weeks = docdate >= CURRENT_DATE - INTERVAL '91' DAY).""",
    """Discount cost definitions (all USD): a markdown lowers the ticket price itself, so inv1.pricebefdi is already the marked-down price (oitm.u_retail_price * (1 - inv1.u_markdown_pct / 100)). Markdown cost = SUM((oitm.u_retail_price - inv1.pricebefdi) * inv1.quantity). Promotion discount cost = SUM((inv1.pricebefdi - inv1.price) * inv1.quantity) on lines with inv1.u_promo_code. Total discount cost = SUM((oitm.u_retail_price - inv1.price) * inv1.quantity). When asked which items, colors, vendors or stores are top, list a ranking (top 10 unless a number is given), not only the single best.""",
]

SQL_PAIRS = [
    ("How are sales trending by store over the last 13 weeks compared with last year?",
     """SELECT w.whsname AS store, w.u_state,
       SUM(o.doctotal) FILTER (WHERE o.docdate >= CURRENT_DATE - INTERVAL '91' DAY) AS sales_last_13_weeks,
       SUM(o.doctotal) FILTER (WHERE o.docdate >= CURRENT_DATE - INTERVAL '455' DAY AND o.docdate < CURRENT_DATE - INTERVAL '364' DAY) AS sales_same_weeks_last_year,
       ROUND(100 * (SUM(o.doctotal) FILTER (WHERE o.docdate >= CURRENT_DATE - INTERVAL '91' DAY)
             / NULLIF(SUM(o.doctotal) FILTER (WHERE o.docdate >= CURRENT_DATE - INTERVAL '455' DAY AND o.docdate < CURRENT_DATE - INTERVAL '364' DAY), 0) - 1), 1) AS growth_pct
FROM sapb1_retail_oinv o
JOIN sapb1_retail_owhs w ON w.whscode = o.u_whscode
GROUP BY w.whsname, w.u_state
ORDER BY growth_pct"""),
    ("Show weekly sales for the Austin store versus the average of the other stores over the last 52 weeks",
     """SELECT DATE_TRUNC('week', o.docdate) AS week,
       SUM(o.doctotal) FILTER (WHERE o.u_whscode = 'ATX01') AS austin_sales,
       SUM(o.doctotal) FILTER (WHERE o.u_whscode NOT IN ('ATX01', 'WEB01')) / 15.0 AS avg_other_store_sales
FROM sapb1_retail_oinv o
WHERE o.docdate >= CURRENT_DATE - INTERVAL '364' DAY
GROUP BY DATE_TRUNC('week', o.docdate)
ORDER BY week"""),
    ("What is the sell-through by category for the current collections versus plan?",
     """WITH rec AS (SELECT i.u_season, i.itmsgrpcod, SUM(d.quantity) AS received
                FROM sapb1_retail_pdn1 d JOIN sapb1_retail_oitm i ON i.itemcode = d.itemcode
                WHERE i.u_launch_date >= CURRENT_DATE - INTERVAL '12' MONTH AND i.u_launch_date <= CURRENT_DATE
                GROUP BY i.u_season, i.itmsgrpcod),
     sold AS (SELECT i.u_season, i.itmsgrpcod, SUM(l.quantity) AS sold
              FROM sapb1_retail_inv1 l JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode GROUP BY i.u_season, i.itmsgrpcod),
     ret AS (SELECT i.u_season, i.itmsgrpcod, SUM(r.quantity) AS returned
             FROM sapb1_retail_rin1 r JOIN sapb1_retail_oitm i ON i.itemcode = r.itemcode GROUP BY i.u_season, i.itmsgrpcod)
SELECT rec.u_season AS collection, g.itmsgrpnam AS category, rec.received AS units_received,
       COALESCE(sold.sold, 0) - COALESCE(ret.returned, 0) AS net_units_sold,
       ROUND(100.0 * (COALESCE(sold.sold, 0) - COALESCE(ret.returned, 0)) / NULLIF(rec.received, 0), 1) AS sell_through_pct,
       p.planned_sell_thru_pct
FROM rec
JOIN sapb1_retail_oitb g ON g.itmsgrpcod = rec.itmsgrpcod
LEFT JOIN sold ON sold.u_season = rec.u_season AND sold.itmsgrpcod = rec.itmsgrpcod
LEFT JOIN ret ON ret.u_season = rec.u_season AND ret.itmsgrpcod = rec.itmsgrpcod
LEFT JOIN sapb1_retail_kd_otb_plan p ON p.u_season = rec.u_season AND p.itmsgrpcod = rec.itmsgrpcod
ORDER BY rec.u_season, sell_through_pct"""),
    ("Which spring/summer styles still have the most stock left?",
     """SELECT i.u_style, g.itmsgrpnam AS category, i.u_season AS collection, SUM(w.onhand) AS units_on_hand,
       SUM(w.onhand * i.avgprice) AS stock_value_at_cost
FROM sapb1_retail_oitw w
JOIN sapb1_retail_oitm i ON i.itemcode = w.itemcode
JOIN sapb1_retail_oitb g ON g.itmsgrpcod = i.itmsgrpcod
WHERE i.u_season LIKE 'SS%' AND i.u_launch_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY i.u_style, g.itmsgrpnam, i.u_season
ORDER BY stock_value_at_cost DESC
LIMIT 20"""),
    ("Show denim units sold versus stock on hand by waist size for the fall collection",
     """WITH s AS (SELECT l.itemcode, SUM(l.quantity) AS sold FROM sapb1_retail_inv1 l GROUP BY l.itemcode),
     oh AS (SELECT itemcode, SUM(onhand) AS on_hand FROM sapb1_retail_oitw GROUP BY itemcode)
SELECT i.u_size AS waist_size, SUM(COALESCE(s.sold, 0)) AS units_sold, SUM(COALESCE(oh.on_hand, 0)) AS units_on_hand
FROM sapb1_retail_oitm i
LEFT JOIN s ON s.itemcode = i.itemcode
LEFT JOIN oh ON oh.itemcode = i.itemcode
WHERE i.itmsgrpcod = 105 AND i.u_season LIKE 'FW%' AND i.u_launch_date >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY i.u_size
ORDER BY i.u_size"""),
    ("Which stores are out of stock of the Alpine Cable Crewneck and which have extra?",
     """SELECT w.whsname AS store, w.u_region, SUM(o.onhand) AS units_on_hand,
       SUM(s.sold_last_4_weeks) AS units_sold_last_4_weeks
FROM sapb1_retail_oitw o
JOIN sapb1_retail_oitm i ON i.itemcode = o.itemcode
JOIN sapb1_retail_owhs w ON w.whscode = o.whscode
LEFT JOIN (SELECT l.itemcode, l.whscode, SUM(l.quantity) AS sold_last_4_weeks
           FROM sapb1_retail_inv1 l JOIN sapb1_retail_oinv h ON h.docentry = l.docentry
           WHERE h.docdate >= CURRENT_DATE - INTERVAL '28' DAY GROUP BY l.itemcode, l.whscode) s
       ON s.itemcode = o.itemcode AND s.whscode = o.whscode
WHERE i.u_style = 'Alpine Cable Crewneck' AND w.u_store_type IN ('Store', 'Online')
GROUP BY w.whsname, w.u_region
ORDER BY units_on_hand"""),
    ("What is the return rate by channel and category over the last 6 months?",
     """SELECT h.u_channel AS channel, g.itmsgrpnam AS category, SUM(l.quantity) AS units_sold,
       SUM(COALESCE(r.qty, 0)) AS units_returned,
       ROUND(100.0 * SUM(COALESCE(r.qty, 0)) / NULLIF(SUM(l.quantity), 0), 1) AS return_rate_pct
FROM sapb1_retail_inv1 l
JOIN sapb1_retail_oinv h ON h.docentry = l.docentry
JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode
JOIN sapb1_retail_oitb g ON g.itmsgrpcod = i.itmsgrpcod
LEFT JOIN (SELECT baseentry, baseline, SUM(quantity) AS qty FROM sapb1_retail_rin1 GROUP BY baseentry, baseline) r
       ON r.baseentry = l.docentry AND r.baseline = l.linenum
WHERE h.docdate >= CURRENT_DATE - INTERVAL '6' MONTH
GROUP BY h.u_channel, g.itmsgrpnam
ORDER BY return_rate_pct DESC"""),
    ("Which styles have the highest online return rate and why?",
     """SELECT i.u_style, SUM(l.quantity) AS units_sold_online, SUM(COALESCE(r.qty, 0)) AS units_returned,
       ROUND(100.0 * SUM(COALESCE(r.qty, 0)) / NULLIF(SUM(l.quantity), 0), 1) AS return_rate_pct,
       ROUND(100.0 * SUM(COALESCE(r.fit_qty, 0)) / NULLIF(SUM(COALESCE(r.qty, 0)), 0), 1) AS pct_returned_for_fit,
       ROUND(100.0 * SUM(COALESCE(r.quality_qty, 0)) / NULLIF(SUM(COALESCE(r.qty, 0)), 0), 1) AS pct_returned_for_quality
FROM sapb1_retail_inv1 l
JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode
LEFT JOIN (SELECT baseentry, baseline, SUM(quantity) AS qty,
                  SUM(CASE WHEN u_return_reason = 'Fit' THEN quantity ELSE 0 END) AS fit_qty,
                  SUM(CASE WHEN u_return_reason = 'Quality' THEN quantity ELSE 0 END) AS quality_qty
           FROM sapb1_retail_rin1 GROUP BY baseentry, baseline) r
       ON r.baseentry = l.docentry AND r.baseline = l.linenum
WHERE l.whscode = 'WEB01'
GROUP BY i.u_style
HAVING SUM(l.quantity) >= 100
ORDER BY return_rate_pct DESC
LIMIT 10"""),
    ("How did the BOGO promotion on basic tees perform, and did it hurt other tops?",
     """SELECT CASE WHEN i.u_basic THEN 'Basic tees & tanks (on promotion)' ELSE 'Other tops' END AS product_set,
       SUM(l.quantity) FILTER (WHERE h.docdate BETWEEN p.start_date - 21 AND p.start_date - 1) AS units_3_weeks_before,
       SUM(l.quantity) FILTER (WHERE h.docdate BETWEEN p.start_date AND p.end_date) AS units_during_promo,
       SUM(l.linetotal - l.quantity * l.grossbuypr) FILTER (WHERE h.docdate BETWEEN p.start_date - 21 AND p.start_date - 1) AS margin_3_weeks_before,
       SUM(l.linetotal - l.quantity * l.grossbuypr) FILTER (WHERE h.docdate BETWEEN p.start_date AND p.end_date) AS margin_during_promo
FROM sapb1_retail_inv1 l
JOIN sapb1_retail_oinv h ON h.docentry = l.docentry
JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode
CROSS JOIN (SELECT start_date, end_date FROM sapb1_retail_kd_promo WHERE promo_type = 'BOGO' ORDER BY start_date DESC LIMIT 1) p
WHERE i.itmsgrpcod = 103 AND i.u_season = 'CORE'
GROUP BY CASE WHEN i.u_basic THEN 'Basic tees & tanks (on promotion)' ELSE 'Other tops' END"""),
    ("How much more do loyalty members spend per transaction than other customers?",
     """SELECT CASE WHEN o.cardcode LIKE 'M%' THEN 'Loyalty member' ELSE 'Anonymous' END AS customer_type,
       COUNT(*) AS transactions, ROUND(AVG(o.doctotal), 2) AS avg_basket_value,
       SUM(o.doctotal) AS net_sales,
       ROUND(100 * SUM(o.doctotal) / SUM(SUM(o.doctotal)) OVER (), 1) AS share_of_sales_pct
FROM sapb1_retail_oinv o
WHERE o.docdate >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY CASE WHEN o.cardcode LIKE 'M%' THEN 'Loyalty member' ELSE 'Anonymous' END"""),
    ("Show knitwear sales by region by week for the last 8 weeks",
     """SELECT DATE_TRUNC('week', h.docdate) AS week, w.u_region AS region, SUM(l.quantity) AS units, SUM(l.linetotal) AS net_sales
FROM sapb1_retail_inv1 l
JOIN sapb1_retail_oinv h ON h.docentry = l.docentry
JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode
JOIN sapb1_retail_owhs w ON w.whscode = h.u_whscode
WHERE i.itmsgrpcod = 102 AND h.docdate >= CURRENT_DATE - INTERVAL '56' DAY
GROUP BY DATE_TRUNC('week', h.docdate), w.u_region
ORDER BY week, region"""),
    ("What is the gross margin by category for the last 12 months, full price versus discounted?",
     """SELECT g.itmsgrpnam AS category,
       SUM(l.linetotal) AS net_sales,
       ROUND(100 * SUM(l.linetotal - l.quantity * l.grossbuypr) / NULLIF(SUM(l.linetotal), 0), 1) AS margin_pct,
       ROUND(100.0 * SUM(l.linetotal) FILTER (WHERE l.u_markdown_pct = 0 AND l.u_promo_code IS NULL) / NULLIF(SUM(l.linetotal), 0), 1) AS full_price_share_pct
FROM sapb1_retail_inv1 l
JOIN sapb1_retail_oinv h ON h.docentry = l.docentry
JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode
JOIN sapb1_retail_oitb g ON g.itmsgrpcod = i.itmsgrpcod
WHERE h.docdate >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY g.itmsgrpnam
ORDER BY net_sales DESC"""),
    ("Top 20 styles by net sales in the last 4 weeks",
     """SELECT i.u_style, g.itmsgrpnam AS category, SUM(l.quantity) AS units, SUM(l.linetotal) AS net_sales
FROM sapb1_retail_inv1 l
JOIN sapb1_retail_oinv h ON h.docentry = l.docentry
JOIN sapb1_retail_oitm i ON i.itemcode = l.itemcode
JOIN sapb1_retail_oitb g ON g.itmsgrpcod = i.itmsgrpcod
WHERE h.docdate >= CURRENT_DATE - INTERVAL '28' DAY
GROUP BY i.u_style, g.itmsgrpnam
ORDER BY net_sales DESC
LIMIT 20"""),
    ("What is on order from vendors by collection?",
     """SELECT p.u_season AS collection, v.cardname AS vendor, SUM(l.openqty) AS units_on_order,
       SUM(l.openqty * l.price) AS value_on_order, MIN(p.docduedate) AS first_due_date
FROM sapb1_retail_por1 l
JOIN sapb1_retail_opor p ON p.docentry = l.docentry
JOIN sapb1_retail_ocrd v ON v.cardcode = p.cardcode
WHERE l.openqty > 0
GROUP BY p.u_season, v.cardname
ORDER BY first_due_date"""),
    ("Show the markdown history for spring outerwear styles",
     """SELECT m.u_style, m.u_season, m.markdown_date, m.markdown_pct, m.reason
FROM sapb1_retail_kd_markdown m
WHERE m.u_style IN (SELECT DISTINCT u_style FROM sapb1_retail_oitm WHERE itmsgrpcod = 101 AND u_season LIKE 'SS%')
  AND m.markdown_date >= CURRENT_DATE - INTERVAL '12' MONTH
ORDER BY m.u_style, m.markdown_date"""),
]

# 8-10 minute demo: chain health -> problem store -> collection performance ->
# overstock -> size curve -> allocation -> weather -> returns -> promo -> loyalty.
DEMO_QUESTIONS = [
    "How are sales trending by store over the last 13 weeks compared with last year?",
    "Show weekly sales for the Austin store versus the average of the other stores over the last 52 weeks",
    "What is the sell-through by category for the current collections versus plan?",
    "Which spring/summer styles still have the most stock left?",
    "Show denim units sold versus stock on hand by waist size for the fall collection",
    "Which stores are out of stock of the Alpine Cable Crewneck and which have extra?",
    "Show knitwear sales by region by week for the last 8 weeks",
    "Which styles have the highest online return rate and why?",
    "How did the BOGO promotion on basic tees perform, and did it hurt other tops?",
    "How much more do loyalty members spend per transaction than other customers?",
]

# Graded question set (easy / medium / complex). Each has a reference query
# (plain Postgres on the demo schema) that build_demo.py --steps threads uses
# to check the AI's answer: "keys" = reference columns that identify a row
# (alternatives in one tuple), "ordered" = the order is part of the answer
# (rankings). Spares replace a question that the AI does not answer correctly.
GRADED_QUESTIONS = [
    dict(level="easy", q="What were net sales and the number of transactions by channel last month?",
         ref="""SELECT o.u_channel, SUM(l.linetotal) AS net_sales, COUNT(DISTINCT o.docentry) AS transactions
FROM sapb1_retail.oinv o JOIN sapb1_retail.inv1 l ON l.docentry = o.docentry
WHERE o.docdate >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND o.docdate < DATE_TRUNC('month', CURRENT_DATE)
GROUP BY o.u_channel""",
         keys=[("u_channel",)]),
    dict(level="easy", q="How many items (SKUs) do we have in each category?",
         ref="""SELECT b.itmsgrpnam, COUNT(*) AS skus FROM sapb1_retail.oitm i
JOIN sapb1_retail.oitb b ON b.itmsgrpcod = i.itmsgrpcod GROUP BY b.itmsgrpnam""",
         keys=[("itmsgrpnam",)]),
    dict(level="easy", q="How many units do we have on hand in each store right now?",
         ref="""SELECT w.whscode, w.whsname, SUM(s.onhand) AS units_on_hand
FROM sapb1_retail.oitw s JOIN sapb1_retail.owhs w ON w.whscode = s.whscode
WHERE w.u_store_type = 'Store' GROUP BY w.whscode, w.whsname""",
         keys=[("whscode", "whsname")]),
    dict(level="medium", q="Who were our top 10 loyalty members by spend this year, and what is each member's loyalty tier?",
         ref="""SELECT o.cardcode, c.cardname, SUM(o.doctotal) AS spend
FROM sapb1_retail.oinv o JOIN sapb1_retail.ocrd c ON c.cardcode = o.cardcode
WHERE o.cardcode LIKE 'M%' AND o.docdate >= DATE_TRUNC('year', CURRENT_DATE)
GROUP BY o.cardcode, c.cardname ORDER BY spend DESC LIMIT 10""",
         keys=[("cardcode", "cardname")], ordered=True),
    dict(level="medium", q="What is the gross margin percentage by category over the last 13 weeks?",
         ref="""SELECT b.itmsgrpnam,
       100 * SUM(l.linetotal - l.quantity * l.grossbuypr) / NULLIF(SUM(l.linetotal), 0) AS margin_pct
FROM sapb1_retail.inv1 l JOIN sapb1_retail.oinv o ON o.docentry = l.docentry
JOIN sapb1_retail.oitm i ON i.itemcode = l.itemcode JOIN sapb1_retail.oitb b ON b.itmsgrpcod = i.itmsgrpcod
WHERE o.docdate >= CURRENT_DATE - 91 GROUP BY b.itmsgrpnam""",
         keys=[("itmsgrpnam",)]),
    dict(level="medium", q="Which 10 stores had the highest average basket value over the last 4 weeks?",
         ref="""SELECT o.u_whscode, w.whsname, SUM(o.doctotal) / COUNT(*) AS avg_basket
FROM sapb1_retail.oinv o JOIN sapb1_retail.owhs w ON w.whscode = o.u_whscode
WHERE o.u_channel = 'Store' AND o.docdate >= CURRENT_DATE - 28
GROUP BY o.u_whscode, w.whsname ORDER BY avg_basket DESC LIMIT 10""",
         keys=[("u_whscode", "whsname")], ordered=True),
    dict(level="medium", q="For sales made in the last 90 days, what percentage of the units sold has been returned, by category?",
         ref="""WITH s AS (SELECT l.docentry, l.linenum, l.quantity, i.itmsgrpcod
  FROM sapb1_retail.inv1 l JOIN sapb1_retail.oinv o ON o.docentry = l.docentry
  JOIN sapb1_retail.oitm i ON i.itemcode = l.itemcode WHERE o.docdate >= CURRENT_DATE - 90),
r AS (SELECT baseentry, baseline, SUM(quantity) AS qty FROM sapb1_retail.rin1 GROUP BY baseentry, baseline)
SELECT b.itmsgrpnam, 100.0 * SUM(COALESCE(r.qty, 0)) / SUM(s.quantity) AS return_pct
FROM s LEFT JOIN r ON r.baseentry = s.docentry AND r.baseline = s.linenum
JOIN sapb1_retail.oitb b ON b.itmsgrpcod = s.itmsgrpcod GROUP BY b.itmsgrpnam""",
         keys=[("itmsgrpnam",)]),
    # A week-by-week version made the AI generate week lists with sequence(),
    # which the engine rejects; two 13-week totals answer the same story.
    dict(level="complex", q="Compare the Austin store's (ATX01) net sales, transactions and average basket over the last 13 weeks with the same 13 weeks last year (364 days earlier)",
         ref="""SELECT
  SUM(l.linetotal) FILTER (WHERE o.docdate >= CURRENT_DATE - 91) AS sales_this_year,
  SUM(l.linetotal) FILTER (WHERE o.docdate < CURRENT_DATE - 364) AS sales_last_year,
  COUNT(DISTINCT o.docentry) FILTER (WHERE o.docdate >= CURRENT_DATE - 91) AS trans_this_year,
  COUNT(DISTINCT o.docentry) FILTER (WHERE o.docdate < CURRENT_DATE - 364) AS trans_last_year
FROM sapb1_retail.oinv o JOIN sapb1_retail.inv1 l ON l.docentry = o.docentry
WHERE o.u_whscode = 'ATX01'
  AND ((o.docdate >= CURRENT_DATE - 91 AND o.docdate < CURRENT_DATE)
    OR (o.docdate >= CURRENT_DATE - 91 - 364 AND o.docdate < CURRENT_DATE - 364))""",
         keys=[]),
    dict(level="complex", q="Which 10 styles sold online in the last 180 days have the highest return rate, counting only styles with at least 100 units sold online in that period?",
         ref="""WITH s AS (SELECT l.docentry, l.linenum, l.quantity, i.u_style
  FROM sapb1_retail.inv1 l JOIN sapb1_retail.oinv o ON o.docentry = l.docentry
  JOIN sapb1_retail.oitm i ON i.itemcode = l.itemcode
  WHERE o.u_channel = 'Online' AND o.docdate >= CURRENT_DATE - 180),
r AS (SELECT baseentry, baseline, SUM(quantity) AS qty FROM sapb1_retail.rin1 GROUP BY baseentry, baseline)
SELECT s.u_style, 100.0 * SUM(COALESCE(r.qty, 0)) / SUM(s.quantity) AS return_pct
FROM s LEFT JOIN r ON r.baseentry = s.docentry AND r.baseline = s.linenum
GROUP BY s.u_style HAVING SUM(s.quantity) >= 100 ORDER BY return_pct DESC LIMIT 10""",
         keys=[("u_style",)], ordered=True),
    dict(level="complex", q="For the SS26 collection, what is the actual sell-through percentage by category compared with the planned sell-through?",
         ref="""WITH items AS (SELECT itemcode, itmsgrpcod FROM sapb1_retail.oitm WHERE u_season = 'SS26'),
sold AS (SELECT i.itmsgrpcod, SUM(l.quantity) AS q FROM sapb1_retail.inv1 l JOIN items i USING (itemcode) GROUP BY 1),
ret AS (SELECT i.itmsgrpcod, SUM(r.quantity) AS q FROM sapb1_retail.rin1 r JOIN items i USING (itemcode) GROUP BY 1),
rec AS (SELECT i.itmsgrpcod, SUM(p.quantity) AS q FROM sapb1_retail.pdn1 p JOIN items i USING (itemcode) GROUP BY 1)
SELECT b.itmsgrpnam, 100.0 * (sold.q - COALESCE(ret.q, 0)) / rec.q AS sell_through_pct, pl.planned_sell_thru_pct
FROM rec JOIN sold USING (itmsgrpcod) LEFT JOIN ret USING (itmsgrpcod)
JOIN sapb1_retail.oitb b USING (itmsgrpcod)
LEFT JOIN sapb1_retail.kd_otb_plan pl ON pl.itmsgrpcod = rec.itmsgrpcod AND pl.u_season = 'SS26'""",
         keys=[("itmsgrpnam",)]),
    # spares
    dict(level="easy", spare=True, q="What were total net sales by region this year?",
         ref="""SELECT w.u_region, SUM(o.doctotal) AS net_sales FROM sapb1_retail.oinv o
JOIN sapb1_retail.owhs w ON w.whscode = o.u_whscode
WHERE o.docdate >= DATE_TRUNC('year', CURRENT_DATE) GROUP BY w.u_region""",
         keys=[("u_region",)]),
    dict(level="medium", spare=True, q="How much did markdowns cost us by category over the last 13 weeks?",
         ref="""SELECT b.itmsgrpnam, SUM((i.u_retail_price - l.pricebefdi) * l.quantity) AS markdown_cost
FROM sapb1_retail.inv1 l JOIN sapb1_retail.oinv o ON o.docentry = l.docentry
JOIN sapb1_retail.oitm i ON i.itemcode = l.itemcode JOIN sapb1_retail.oitb b ON b.itmsgrpcod = i.itmsgrpcod
WHERE o.docdate >= CURRENT_DATE - 91 GROUP BY b.itmsgrpnam""",
         keys=[("itmsgrpnam",)]),
    dict(level="complex", spare=True, q="What share of net sales came from loyalty members in each month this year?",
         ref="""SELECT DATE_TRUNC('month', docdate)::date AS month,
       100 * SUM(doctotal) FILTER (WHERE cardcode LIKE 'M%') / SUM(doctotal) AS loyalty_share_pct
FROM sapb1_retail.oinv WHERE docdate >= DATE_TRUNC('year', CURRENT_DATE) GROUP BY 1""",
         keys=[("month",)]),
]

# Forecast threads: (question, frequency, periods). Each answer is one date column
# and one number per complete period; build_demo.py --steps threads saves the thread
# and runs the Forecast tab on it (MS = monthly, W = weekly, D = daily).
FORECAST_QUESTIONS = [
    ("Show total net sales per week for each of the last 100 complete weeks", "W", 12),
    ("Show the number of webstore orders per day for the last 365 days, excluding today", "D", 30),
]
