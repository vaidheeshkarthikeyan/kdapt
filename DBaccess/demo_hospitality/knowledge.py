"""Knowledge for the Hospitality ModelSet (Cascade Hotels & Resorts: Opera + Simphony + SAP B1).

INSTRUCTIONS   business definitions the AI must follow (stored as default instructions)
SQL_PAIRS      verified question -> SQL examples (each is test-run before it is stored)
DEMO_QUESTIONS the 8-10 minute demo script, in presentation order

SQL uses wren-ui model names (opera_*, simphony_*, sapb1_hotel_*). Used by DBaccess/build_demo.py.
"""

INSTRUCTIONS = [
    """Three systems are combined here. Rooms come from the Opera PMS (opera_* tables: opera_property with property_code SEA = Seattle, SCT = Scottsdale, DEN = Denver, PDX = Portland; opera_reservation; opera_reservation_daily = one row per occupied room night; opera_room_inventory_daily; opera_property_budget). Restaurant and bar sales come from the Simphony POS (simphony_*: revenue_center = outlet, guest_check, check_detail, menu_item, time_card). Purchasing comes from SAP Business One (sapb1_hotel_*: opdn/pdn1 goods receipts, opor/por1 purchase orders, opch A/P invoices, oitm ingredients, kd_recipe recipes). Links: sapb1_hotel_owhs.u_rvc_number = simphony_revenue_center.rvc_number (one storeroom per outlet); simphony_guest_check.reservation_id = opera_reservation.reservation_id (checks charged to a room); sapb1_hotel_kd_recipe.menu_item_id = simphony_menu_item.menu_item_id.""",
    """Hotel KPIs: occupancy % = SUM(rooms_sold) / SUM(rooms_available) * 100 from opera_room_inventory_daily (business_date). ADR (average daily rate) = SUM(opera_reservation_daily.room_revenue) / COUNT(*) of room nights. RevPAR = room revenue / SUM(rooms_available). Budgets are monthly in opera_property_budget (budget_occupancy_pct, budget_adr, budget_revpar, budget_room_revenue). Midweek = Monday-Wednesday nights (EXTRACT(ISODOW) IN 1,2,3), weekend = Friday-Saturday. Future stay dates in opera_reservation_daily are reservations on the books.""",
    """Reservation analysis: opera_reservation has segment_code (Corporate, Leisure, Group, Government, Airline Crew), channel_code (WEB brand website, CALL, OTA-TN and OTA-SF online travel agencies, GDS, GRP group, WALK), rate_code, company_id (-> opera_company_profile.company_name), reservation_status (Checked Out, In House, Reserved, Cancelled, No Show) and commission_amount. Cancellation rate % = cancelled reservations / all reservations * 100 (by arrival_date). OTA = channel_code LIKE 'OTA%'.""",
    """F&B KPIs: F&B revenue = SUM(simphony_check_detail.line_total); food revenue = lines whose menu item major_group = 'Food'; covers = SUM(simphony_guest_check.covers); average check per cover = revenue / covers. Food cost % of an outlet = food purchases received in SAP B1 (SUM(sapb1_hotel_pdn1.linetotal) for ingredients whose oitm.u_category <> 'Beverage', storeroom linked by owhs.u_rvc_number) / food revenue from Simphony for the same period * 100. Labor cost per cover = SUM(simphony_time_card.labor_cost) / covers. Recipe (theoretical) cost of a menu item = SUM(kd_recipe.quantity * oitm.avgprice); contribution margin = menu_price - recipe cost. Pike & Pine Steakhouse is rvc_number 101; In-Room Dining Scottsdale is 203. For food cost % or beverage cost % ALWAYS use the KPI model sapb1_hotel_v_outlet_food_cost_monthly (one row per outlet per month, already combining SAP B1 purchases and Simphony revenue).""",
    """All money is USD. For relative dates use CURRENT_DATE (e.g. last 13 weeks = date >= CURRENT_DATE - INTERVAL '91' DAY, same period last year = shift by 364 days).""",
]

SQL_PAIRS = [
    ("Show occupancy, ADR and RevPAR by property for the last 12 months",
     """WITH inv AS (SELECT property_code, DATE_TRUNC('month', business_date) AS month,
                       SUM(rooms_available) AS rooms_available, SUM(rooms_sold) AS rooms_sold
                FROM opera_room_inventory_daily
                WHERE business_date >= CURRENT_DATE - INTERVAL '12' MONTH AND business_date < CURRENT_DATE
                GROUP BY property_code, DATE_TRUNC('month', business_date)),
     rev AS (SELECT property_code, DATE_TRUNC('month', stay_date) AS month, SUM(room_revenue) AS room_revenue
             FROM opera_reservation_daily
             WHERE stay_date >= CURRENT_DATE - INTERVAL '12' MONTH AND stay_date < CURRENT_DATE
             GROUP BY property_code, DATE_TRUNC('month', stay_date))
SELECT p.property_name, i.month, ROUND(100.0 * i.rooms_sold / i.rooms_available, 1) AS occupancy_pct,
       ROUND(r.room_revenue / NULLIF(i.rooms_sold, 0), 2) AS adr, ROUND(r.room_revenue / i.rooms_available, 2) AS revpar
FROM inv i
JOIN rev r ON r.property_code = i.property_code AND r.month = i.month
JOIN opera_property p ON p.property_code = i.property_code
ORDER BY p.property_name, i.month"""),
    ("How has Seattle's midweek occupancy changed compared with last year?",
     """SELECT DATE_TRUNC('month', business_date) AS month,
       ROUND(100.0 * SUM(rooms_sold) FILTER (WHERE EXTRACT(ISODOW FROM business_date) IN (1, 2, 3)) /
             NULLIF(SUM(rooms_available) FILTER (WHERE EXTRACT(ISODOW FROM business_date) IN (1, 2, 3)), 0), 1) AS midweek_occupancy_pct,
       ROUND(100.0 * SUM(rooms_sold) FILTER (WHERE EXTRACT(ISODOW FROM business_date) IN (5, 6)) /
             NULLIF(SUM(rooms_available) FILTER (WHERE EXTRACT(ISODOW FROM business_date) IN (5, 6)), 0), 1) AS weekend_occupancy_pct
FROM opera_room_inventory_daily
WHERE property_code = 'SEA' AND business_date >= CURRENT_DATE - INTERVAL '24' MONTH AND business_date < CURRENT_DATE
GROUP BY DATE_TRUNC('month', business_date)
ORDER BY month"""),
    ("Which corporate accounts produced the most room nights in Seattle, by month?",
     """SELECT c.company_name, c.account_status, DATE_TRUNC('month', n.stay_date) AS month, COUNT(*) AS room_nights,
       SUM(n.room_revenue) AS room_revenue
FROM opera_reservation_daily n
JOIN opera_reservation r ON r.reservation_id = n.reservation_id
JOIN opera_company_profile c ON c.company_id = r.company_id
WHERE n.property_code = 'SEA' AND n.stay_date >= CURRENT_DATE - INTERVAL '12' MONTH AND n.stay_date < CURRENT_DATE
GROUP BY c.company_name, c.account_status, DATE_TRUNC('month', n.stay_date)
ORDER BY c.company_name, month"""),
    ("How is RevPAR tracking against budget by property for the last 3 months?",
     """WITH inv AS (SELECT property_code, DATE_TRUNC('month', business_date) AS month, SUM(rooms_available) AS rooms_available
                FROM opera_room_inventory_daily GROUP BY property_code, DATE_TRUNC('month', business_date)),
     rev AS (SELECT property_code, DATE_TRUNC('month', stay_date) AS month, SUM(room_revenue) AS room_revenue
             FROM opera_reservation_daily GROUP BY property_code, DATE_TRUNC('month', stay_date))
SELECT p.property_name, i.month, ROUND(r.room_revenue / i.rooms_available, 2) AS actual_revpar, b.budget_revpar,
       ROUND(100 * (r.room_revenue / i.rooms_available / b.budget_revpar - 1), 1) AS variance_pct
FROM inv i
JOIN rev r ON r.property_code = i.property_code AND r.month = i.month
JOIN opera_property_budget b ON b.property_code = i.property_code AND b.budget_month = i.month
JOIN opera_property p ON p.property_code = i.property_code
WHERE i.month >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '3' MONTH AND i.month < DATE_TRUNC('month', CURRENT_DATE)
ORDER BY p.property_name, i.month"""),
    ("What is the booking channel mix and commission cost at Scottsdale compared with last year?",
     """SELECT ch.channel_name,
       COUNT(*) FILTER (WHERE n.stay_date >= CURRENT_DATE - INTERVAL '182' DAY AND n.stay_date < CURRENT_DATE) AS room_nights_last_6_months,
       COUNT(*) FILTER (WHERE n.stay_date >= CURRENT_DATE - INTERVAL '546' DAY AND n.stay_date < CURRENT_DATE - INTERVAL '364' DAY) AS room_nights_same_period_last_year,
       ROUND(SUM(n.room_revenue * ch.commission_pct / 100) FILTER (WHERE n.stay_date >= CURRENT_DATE - INTERVAL '182' DAY AND n.stay_date < CURRENT_DATE), 2) AS commission_last_6_months
FROM opera_reservation_daily n
JOIN opera_reservation r ON r.reservation_id = n.reservation_id
JOIN opera_booking_channel ch ON ch.channel_code = r.channel_code
WHERE n.property_code = 'SCT'
GROUP BY ch.channel_name
ORDER BY room_nights_last_6_months DESC"""),
    ("Which channels have the highest cancellation rate?",
     """SELECT ch.channel_name, COUNT(*) AS reservations,
       ROUND(100.0 * SUM(CASE WHEN r.reservation_status = 'Cancelled' THEN 1 ELSE 0 END) / COUNT(*), 1) AS cancellation_rate_pct,
       ROUND(100.0 * SUM(CASE WHEN r.reservation_status = 'No Show' THEN 1 ELSE 0 END) / COUNT(*), 1) AS no_show_rate_pct
FROM opera_reservation r
JOIN opera_booking_channel ch ON ch.channel_code = r.channel_code
WHERE r.arrival_date >= CURRENT_DATE - INTERVAL '12' MONTH AND r.arrival_date < CURRENT_DATE
GROUP BY ch.channel_name
ORDER BY cancellation_rate_pct DESC"""),
    ("Show Denver's daily occupancy and ADR for the last 6 weeks",
     """SELECT i.business_date, ROUND(100.0 * i.rooms_sold / i.rooms_available, 1) AS occupancy_pct,
       ROUND(AVG(n.room_revenue), 2) AS adr
FROM opera_room_inventory_daily i
LEFT JOIN opera_reservation_daily n ON n.property_code = i.property_code AND n.stay_date = i.business_date
WHERE i.property_code = 'DEN' AND i.business_date >= CURRENT_DATE - INTERVAL '42' DAY AND i.business_date < CURRENT_DATE
GROUP BY i.business_date, i.rooms_sold, i.rooms_available
ORDER BY i.business_date"""),
    ("What is on the books for the next 30 days by property?",
     """SELECT p.property_name, COUNT(*) AS room_nights_on_books, SUM(n.room_revenue) AS room_revenue_on_books,
       ROUND(AVG(n.room_revenue), 2) AS adr_on_books
FROM opera_reservation_daily n
JOIN opera_property p ON p.property_code = n.property_code
WHERE n.stay_date >= CURRENT_DATE AND n.stay_date < CURRENT_DATE + INTERVAL '30' DAY
GROUP BY p.property_name
ORDER BY room_revenue_on_books DESC"""),
    ("What is the food cost percentage by outlet by month?",
     """SELECT outlet, month, food_revenue, food_purchases, food_cost_pct
FROM sapb1_hotel_v_outlet_food_cost_monthly
WHERE month >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '12' MONTH
ORDER BY outlet, month"""),
    ("How have beef prices changed over the last 12 months?",
     """SELECT DATE_TRUNC('month', d.docdate) AS month, i.itemname, ROUND(SUM(l.linetotal) / SUM(l.quantity), 2) AS avg_price_paid
FROM sapb1_hotel_pdn1 l
JOIN sapb1_hotel_opdn d ON d.docentry = l.docentry
JOIN sapb1_hotel_oitm i ON i.itemcode = l.itemcode
WHERE l.itemcode LIKE 'BEEF%' AND d.docdate >= CURRENT_DATE - INTERVAL '12' MONTH
GROUP BY DATE_TRUNC('month', d.docdate), i.itemname
ORDER BY i.itemname, month"""),
    ("Show the menu engineering analysis for Pike & Pine Steakhouse",
     """WITH sales AS (SELECT m.menu_item_id, m.item_name, m.family_group, m.menu_price, SUM(x.quantity) AS units_sold
                  FROM simphony_check_detail x
                  JOIN simphony_guest_check c ON c.check_id = x.check_id
                  JOIN simphony_menu_item m ON m.menu_item_id = x.menu_item_id
                  WHERE c.rvc_number = 101 AND m.major_group = 'Food' AND c.business_date >= CURRENT_DATE - INTERVAL '90' DAY
                  GROUP BY m.menu_item_id, m.item_name, m.family_group, m.menu_price),
     cost AS (SELECT r.menu_item_id, SUM(r.quantity * i.avgprice) AS recipe_cost
              FROM sapb1_hotel_kd_recipe r JOIN sapb1_hotel_oitm i ON i.itemcode = r.itemcode
              GROUP BY r.menu_item_id),
     scored AS (SELECT s.item_name, s.family_group, s.units_sold, s.menu_price, ROUND(c.recipe_cost, 2) AS recipe_cost,
                       ROUND(s.menu_price - c.recipe_cost, 2) AS contribution_margin,
                       ROUND(100 * c.recipe_cost / s.menu_price, 1) AS food_cost_pct,
                       AVG(s.units_sold) OVER () AS avg_units, AVG(s.menu_price - c.recipe_cost) OVER () AS avg_margin
                FROM sales s JOIN cost c ON c.menu_item_id = s.menu_item_id)
SELECT item_name, family_group, units_sold, menu_price, recipe_cost, contribution_margin, food_cost_pct,
       CASE WHEN units_sold >= 0.7 * avg_units AND contribution_margin >= avg_margin THEN 'Star'
            WHEN units_sold >= 0.7 * avg_units THEN 'Plowhorse'
            WHEN contribution_margin >= avg_margin THEN 'Puzzle'
            ELSE 'Dog' END AS menu_class
FROM scored
ORDER BY units_sold DESC"""),
    ("What is the labor cost per cover by outlet by month?",
     """WITH labor AS (SELECT rvc_number, DATE_TRUNC('month', business_date) AS month, SUM(labor_cost) AS labor_cost, SUM(hours_worked) AS hours
                  FROM simphony_time_card WHERE business_date >= CURRENT_DATE - INTERVAL '12' MONTH
                  GROUP BY rvc_number, DATE_TRUNC('month', business_date)),
     covers AS (SELECT rvc_number, DATE_TRUNC('month', business_date) AS month, SUM(covers) AS covers
                FROM simphony_guest_check WHERE business_date >= CURRENT_DATE - INTERVAL '12' MONTH
                GROUP BY rvc_number, DATE_TRUNC('month', business_date))
SELECT r.rvc_name AS outlet, l.month, c.covers, l.hours, l.labor_cost, ROUND(l.labor_cost / NULLIF(c.covers, 0), 2) AS labor_cost_per_cover
FROM labor l
JOIN covers c ON c.rvc_number = l.rvc_number AND c.month = l.month
JOIN simphony_revenue_center r ON r.rvc_number = l.rvc_number
ORDER BY outlet, l.month"""),
    ("F&B revenue, covers and average check per cover by outlet for the last 3 months",
     """SELECT r.rvc_name AS outlet, p.property_name, SUM(c.check_total) AS revenue, SUM(c.covers) AS covers,
       ROUND(SUM(c.check_total) / NULLIF(SUM(c.covers), 0), 2) AS avg_check_per_cover
FROM simphony_guest_check c
JOIN simphony_revenue_center r ON r.rvc_number = c.rvc_number
JOIN opera_property p ON p.property_code = r.property_code
WHERE c.business_date >= CURRENT_DATE - INTERVAL '3' MONTH
GROUP BY r.rvc_name, p.property_name
ORDER BY revenue DESC"""),
    ("How much F&B revenue is charged to hotel rooms by outlet?",
     """SELECT r.rvc_name AS outlet, SUM(c.check_total) AS total_revenue,
       SUM(c.check_total) FILTER (WHERE c.reservation_id IS NOT NULL) AS charged_to_room,
       ROUND(100.0 * SUM(c.check_total) FILTER (WHERE c.reservation_id IS NOT NULL) / NULLIF(SUM(c.check_total), 0), 1) AS pct_charged_to_room
FROM simphony_guest_check c
JOIN simphony_revenue_center r ON r.rvc_number = c.rvc_number
WHERE c.business_date >= CURRENT_DATE - INTERVAL '3' MONTH
GROUP BY r.rvc_name
ORDER BY pct_charged_to_room DESC"""),
    ("Which segments drive room revenue at each property this year?",
     """SELECT p.property_name, r.segment_code, COUNT(*) AS room_nights, SUM(n.room_revenue) AS room_revenue,
       ROUND(AVG(n.room_revenue), 2) AS adr
FROM opera_reservation_daily n
JOIN opera_reservation r ON r.reservation_id = n.reservation_id
JOIN opera_property p ON p.property_code = n.property_code
WHERE n.stay_date >= DATE_TRUNC('year', CURRENT_DATE) AND n.stay_date < CURRENT_DATE
GROUP BY p.property_name, r.segment_code
ORDER BY p.property_name, room_revenue DESC"""),
]

# 8-10 minute demo: portfolio KPIs -> Seattle problem -> its cause -> budget ->
# distribution cost -> cancellations -> event demand -> F&B margin -> menu -> labor.
DEMO_QUESTIONS = [
    "Show occupancy, ADR and RevPAR by property for the last 12 months",
    "How has Seattle's midweek occupancy changed compared with last year?",
    "Which corporate accounts produced the most room nights in Seattle, by month?",
    "How is RevPAR tracking against budget by property for the last 3 months?",
    "What is the booking channel mix and commission cost at Scottsdale compared with last year?",
    "Which channels have the highest cancellation rate?",
    "Show Denver's daily occupancy and ADR for the last 6 weeks",
    "What is the food cost percentage by outlet by month?",
    "Show the menu engineering analysis for Pike & Pine Steakhouse",
    "What is the labor cost per cover by outlet by month?",
]

# Graded question set (easy / medium / complex). Each has a reference query
# (plain Postgres on the demo schema) that build_demo.py --steps threads uses
# to check the AI's answer: "keys" = reference columns that identify a row
# (alternatives in one tuple), "ordered" = the order is part of the answer
# (rankings). Spares replace a question that the AI does not answer correctly.
GRADED_QUESTIONS = [
    dict(level="easy", q="What was the occupancy percentage for each property last month?",
         ref="""SELECT p.property_code, p.property_name, 100.0 * SUM(i.rooms_sold) / SUM(i.rooms_available) AS occupancy_pct
FROM opera.room_inventory_daily i JOIN opera.property p ON p.property_code = i.property_code
WHERE i.business_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND i.business_date < DATE_TRUNC('month', CURRENT_DATE)
GROUP BY p.property_code, p.property_name""",
         keys=[("property_code", "property_name")]),
    dict(level="easy", q="How many reservations were booked through each booking channel this year?",
         ref="""SELECT r.channel_code, c.channel_name, COUNT(*) AS reservations
FROM opera.reservation r JOIN opera.booking_channel c ON c.channel_code = r.channel_code
WHERE r.booking_date >= DATE_TRUNC('year', CURRENT_DATE) GROUP BY r.channel_code, c.channel_name""",
         keys=[("channel_code", "channel_name")]),
    dict(level="easy", q="What was the total food and beverage revenue by outlet last month?",
         ref="""SELECT g.rvc_number, rc.rvc_name, SUM(d.line_total) AS revenue
FROM simphony.check_detail d JOIN simphony.guest_check g ON g.check_id = d.check_id
JOIN simphony.revenue_center rc ON rc.rvc_number = g.rvc_number
WHERE g.business_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND g.business_date < DATE_TRUNC('month', CURRENT_DATE)
GROUP BY g.rvc_number, rc.rvc_name""",
         keys=[("rvc_number", "rvc_name")]),
    dict(level="medium", q="What were the ADR and RevPAR for each property last month?",
         ref="""WITH rev AS (SELECT property_code, SUM(room_revenue) AS rev, COUNT(*) AS nights FROM opera.reservation_daily
  WHERE stay_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND stay_date < DATE_TRUNC('month', CURRENT_DATE)
  GROUP BY property_code),
inv AS (SELECT property_code, SUM(rooms_available) AS avail FROM opera.room_inventory_daily
  WHERE business_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND business_date < DATE_TRUNC('month', CURRENT_DATE)
  GROUP BY property_code)
SELECT p.property_code, p.property_name, rev.rev / rev.nights AS adr, rev.rev / inv.avail AS revpar
FROM opera.property p JOIN rev USING (property_code) JOIN inv USING (property_code)""",
         keys=[("property_code", "property_name")]),
    dict(level="medium", q="What is the cancellation rate by booking channel for reservations arriving in the last 90 days?",
         ref="""SELECT r.channel_code, c.channel_name,
       100.0 * SUM(CASE WHEN r.reservation_status = 'Cancelled' THEN 1 ELSE 0 END) / COUNT(*) AS cancel_pct
FROM opera.reservation r JOIN opera.booking_channel c ON c.channel_code = r.channel_code
WHERE r.arrival_date >= CURRENT_DATE - 90 AND r.arrival_date < CURRENT_DATE
GROUP BY r.channel_code, c.channel_name""",
         keys=[("channel_code", "channel_name")]),
    dict(level="medium", q="Which 10 corporate accounts generated the most room revenue from nights stayed so far this year?",
         ref="""SELECT cp.company_name, SUM(d.room_revenue) AS room_revenue
FROM opera.reservation_daily d JOIN opera.reservation r ON r.reservation_id = d.reservation_id
JOIN opera.company_profile cp ON cp.company_id = r.company_id
WHERE d.stay_date >= DATE_TRUNC('year', CURRENT_DATE) AND d.stay_date < CURRENT_DATE
GROUP BY cp.company_name ORDER BY room_revenue DESC LIMIT 10""",
         keys=[("company_name",)], ordered=True),
    dict(level="medium", q="What was the food cost percentage for each outlet in each of the last 3 complete months?",
         ref="""SELECT rvc_number, outlet, month::date AS month, food_cost_pct FROM sapb1_hotel.v_outlet_food_cost_monthly
WHERE month >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '3 months' AND month < DATE_TRUNC('month', CURRENT_DATE)""",
         keys=[("rvc_number", "outlet"), ("month",)]),
    # Asked as a plain comparison the AI answered week by week; asking for one
    # figure per period gives the two numbers the story needs.
    dict(level="complex", q="What was Seattle's overall midweek (Monday to Wednesday night) occupancy percentage over the last 13 weeks, and what was it over the same 13 weeks last year? Give one figure for each period",
         ref="""SELECT
  100.0 * SUM(rooms_sold) FILTER (WHERE business_date >= CURRENT_DATE - 91)
        / SUM(rooms_available) FILTER (WHERE business_date >= CURRENT_DATE - 91) AS this_year_pct,
  100.0 * SUM(rooms_sold) FILTER (WHERE business_date < CURRENT_DATE - 364 + 0)
        / SUM(rooms_available) FILTER (WHERE business_date < CURRENT_DATE - 364 + 0) AS last_year_pct
FROM opera.room_inventory_daily
WHERE property_code = 'SEA' AND EXTRACT(ISODOW FROM business_date) IN (1, 2, 3)
  AND ((business_date >= CURRENT_DATE - 91 AND business_date < CURRENT_DATE)
    OR (business_date >= CURRENT_DATE - 91 - 364 AND business_date < CURRENT_DATE - 364))""",
         keys=[]),
    dict(level="complex", q="What is the labor cost per cover by outlet over the last 4 weeks?",
         ref="""WITH lab AS (SELECT rvc_number, SUM(labor_cost) AS labor FROM simphony.time_card
  WHERE business_date >= CURRENT_DATE - 28 GROUP BY rvc_number),
cov AS (SELECT rvc_number, SUM(covers) AS covers FROM simphony.guest_check
  WHERE business_date >= CURRENT_DATE - 28 GROUP BY rvc_number)
SELECT rc.rvc_number, rc.rvc_name, lab.labor / NULLIF(cov.covers, 0) AS labor_per_cover
FROM simphony.revenue_center rc JOIN lab USING (rvc_number) JOIN cov USING (rvc_number)""",
         keys=[("rvc_number", "rvc_name")]),
    dict(level="complex", q="At Pike & Pine Steakhouse, which 10 menu items with a recipe have the lowest contribution margin (menu price minus recipe cost)?",
         ref="""SELECT m.item_name, m.menu_price - SUM(k.quantity * i.avgprice) AS contribution_margin
FROM simphony.menu_item m JOIN sapb1_hotel.kd_recipe k ON k.menu_item_id = m.menu_item_id
JOIN sapb1_hotel.oitm i ON i.itemcode = k.itemcode
WHERE m.rvc_number = 101 GROUP BY m.menu_item_id, m.item_name, m.menu_price
ORDER BY contribution_margin LIMIT 10""",
         keys=[("item_name",)], ordered=True),
    # spares
    dict(level="easy", spare=True, q="How many rooms does each property have?",
         ref="""SELECT property_code, property_name, total_rooms FROM opera.property""",
         keys=[("property_code", "property_name")]),
    dict(level="medium", spare=True, q="What is the average check per cover by outlet over the last 4 weeks?",
         ref="""WITH rev AS (SELECT g.rvc_number, SUM(d.line_total) AS rev FROM simphony.check_detail d
  JOIN simphony.guest_check g ON g.check_id = d.check_id WHERE g.business_date >= CURRENT_DATE - 28 GROUP BY 1),
cov AS (SELECT rvc_number, SUM(covers) AS covers FROM simphony.guest_check WHERE business_date >= CURRENT_DATE - 28 GROUP BY 1)
SELECT rc.rvc_number, rc.rvc_name, rev.rev / NULLIF(cov.covers, 0) AS avg_check_per_cover
FROM simphony.revenue_center rc JOIN rev USING (rvc_number) JOIN cov USING (rvc_number)""",
         keys=[("rvc_number", "rvc_name")]),
    dict(level="complex", spare=True, q="How did each property's actual RevPAR compare with its budgeted RevPAR last month?",
         ref="""WITH rev AS (SELECT property_code, SUM(room_revenue) AS rev FROM opera.reservation_daily
  WHERE stay_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND stay_date < DATE_TRUNC('month', CURRENT_DATE) GROUP BY 1),
inv AS (SELECT property_code, SUM(rooms_available) AS avail FROM opera.room_inventory_daily
  WHERE business_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month' AND business_date < DATE_TRUNC('month', CURRENT_DATE) GROUP BY 1)
SELECT p.property_code, p.property_name, rev.rev / inv.avail AS actual_revpar, b.budget_revpar
FROM opera.property p JOIN rev USING (property_code) JOIN inv USING (property_code)
JOIN opera.property_budget b ON b.property_code = p.property_code
 AND b.budget_month = DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '1 month'""",
         keys=[("property_code", "property_name")]),
]

# Forecast threads: (question, frequency, periods). Each answer is one date column
# and one number per complete period; build_demo.py --steps threads saves the thread
# and runs the Forecast tab on it (MS = monthly, W = weekly, D = daily).
FORECAST_QUESTIONS = [
    ("Show total occupied rooms across all properties per day for the last 365 days, excluding today and future dates", "D", 30),
    ("Show total food and beverage revenue across all outlets per week for each of the last 100 complete weeks", "W", 12),
]
