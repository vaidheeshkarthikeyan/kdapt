# KDAPT industry demo playbook

Four industries, four ERPs, one KDAPT. Each industry is a separate ModelSet.
Switch between them with the ModelSet switcher at the top of the sidebar. Plan
8–10 minutes per industry: ask the questions in order, and each answer should
lead naturally into the next question.

| ModelSet | Company (fictional, US) | Source systems imitated |
|---|---|---|
| Manufacturing (Dynamics AX) | Ridgeline Flow Systems: pumps, valves, packages (Dayton, OH) | Microsoft Dynamics AX 2012 |
| Wholesale (Sage) | Harbor & Hearth Home Goods: homewares importer (NJ) | Sage 100/X3-style ERP |
| Retail (SAP Business One) | Northloom Apparel: 16 stores + webstore | SAP Business One |
| Hospitality (Opera + Simphony + SAP B1) | Cascade Hotels & Resorts: 4 hotels, 8 outlets | Oracle Opera PMS + Oracle Simphony POS + SAP B1 |

**The "different ERPs" message:** the customer's data lives in different
systems. KDAPT reads each one using its native table names (AX's `prod_table`,
SAP B1's `OINV`, Opera's reservations, Simphony's guest checks). Users ask in
plain English and get the SQL, the table and a chart. Hospitality goes
further: one question joins three systems, for example food cost % = SAP B1
purchases ÷ Simphony sales.

**Timing:** answers take about 15–50 seconds.
Ask the first question of each industry before you start talking, so the
answer is ready when you finish the setup.

---

## 1. Manufacturing: Ridgeline Flow Systems (Dynamics AX)

**Setup line:** "A $110M pump and valve maker. On-time delivery to customers
is slipping, and the plant manager wants to know why."

| # | Ask | What it shows |
|---|---|---|
| 1 | What was our on-time delivery to customers by month? | Customer on-time delivery falls from about 93% to about 65% over the last 3 months. |
| 2 | What are the main reasons production orders finished late, by month? | Late orders jump from about 20% to about 57%. The reasons are *Waiting for castings* and *Paint line backlog*. |
| 3 | Show work center utilization for the last 12 weeks | PNT-01 (paint line) is at about 99%, the bottleneck. It has run one shift since mid-August while demand rose. |
| 4 | Show scrap rate by work center by week for the last 26 weeks | CNC-04 scrap jumps from about 2% to about 7% in the last 8 weeks. |
| 5 | Which vendor's castings are causing the scrap on CNC-04? | Traced through the casting lots to **Great Lakes Castings**, error cause casting porosity. |
| 6 | Which vendors are getting worse at delivering on time? | Great Lakes on-time delivery fell from about 92% to about 59%, which also explains the material delays. |
| 7 | What is the OEE by work center for the last 13 weeks? | Availability × performance × quality per machine. CNC-04's quality and performance are dragging. |
| 8 | Show standard versus actual cost for 316 stainless steel products by month | Actual cost exceeds standard as 316 SS rises about 18%: margin squeeze on stainless valves. |
| 9 | Which customers ordered more in the last 8 weeks than in the 8 weeks before? | Apex Fluid Systems (OEM) orders tripled, which is the extra load on the paint line. |
| 10 | What is the planned load on each work center for the next 8 weeks compared with capacity? | Forward look: where the next bottleneck will be. |

**Close:** "Late deliveries, a quality problem, a supplier problem and a
capacity problem: all in under 10 minutes, without a report writer."

## 2. Wholesale: Harbor & Hearth Home Goods (Sage)

**Setup line:** "An importer heading into peak season. The buyer wants to know
what's going to run out, what to order and where the cash is."

| # | Ask | What it shows |
|---|---|---|
| 1 | What are the biggest supply chain red flags? | The planning engine's risks, ranked: Ningbo Hengda material shortage and on-time decline at the top. |
| 2 | Which Christmas products are going to stock out within the next 3 weeks? | About a third of the Christmas range is short for peak. |
| 3 | What do we need to order this week and from which factory? | Order recommendations with the recommended factory and cost. |
| 4 | Which containers are delayed and what is on them? | Christmas containers 12–19 days late (Singapore transshipment), plus Savannah port congestion. |
| 5 | Which factory is getting worse at delivering on time? | Ningbo Hengda: about 82% → 62% on time. |
| 6 | Forecast demand for the next 13 weeks by product group | The forecast (try *show it as a chart*). |
| 7 | How has the polypropylene price moved over the last 12 months? | PP up about 21% in 3 months: cost risk. |
| 8 | Show stock on hand versus stock on order by product group | SOH vs SOO, the customer's own term. |
| 9 | Which customers have overdue invoices and how much is overdue? | **ValueCorner Retail Group**: about $365k overdue, up to 93 days, on credit hold. |
| 10 | What is the gross margin by customer over the last 12 months? | Margin by account, so who's worth chasing. |

**Bonus:** open **Supply Chain** in the sidebar for the Control Tower page:
KPIs, shortages, order recommendations, and a planning run that takes about
6 seconds.

## 3. Retail: Northloom Apparel (SAP Business One)

**Setup line:** "A 16-store fashion chain plus a webstore. The merchandising
team's Monday meeting."

| # | Ask | What it shows |
|---|---|---|
| 1 | How are sales trending by store over the last 13 weeks compared with last year? | The chain is about +2%, but **Austin is about −26%**. |
| 2 | Show weekly sales for the Austin store versus the average of the other stores over the last 52 weeks | The drop starts about 5 months ago, when a competitor opened nearby. |
| 3 | What is the sell-through by category for the current collections versus plan? | Spring outerwear sell-through is about 33%, against a 70% plan. |
| 4 | Which spring/summer styles still have the most stock left? | The overbought outerwear styles: markdown candidates. |
| 5 | Show denim units sold versus stock on hand by waist size for the fall collection | Sizes 32/34 sold out, while 28/38/40 pile up: the buy was flat across sizes. |
| 6 | Which stores are out of stock of the Alpine Cable Crewneck and which have extra? | Sold out in Midwest/Mountain stores, stuck in Texas and Arizona: a transfer opportunity. |
| 7 | Show knitwear sales by region by week for the last 8 weeks | The cold snap: knitwear up about 1.7× in cold regions. |
| 8 | Which styles have the highest online return rate and why? | Marlow Wrap Dress: about 31% returned online (fit) vs about 8–9% in stores. |
| 9 | How did the BOGO promotion on basic tees perform, and did it hurt other tops? | Basic tees up about 1.7×, other tops down to about 0.64×: cannibalization. |
| 10 | How much more do loyalty members spend per transaction than other customers? | About $198 vs $99: about 2× per basket. |

## 4. Hospitality: Cascade Hotels & Resorts (Opera + Simphony + SAP B1)

**Setup line:** "Four hotels on three different systems. The GM wants one
view of rooms, restaurants and cost."

| # | Ask | What it shows |
|---|---|---|
| 1 | Show occupancy, ADR and RevPAR by property for the last 12 months | Portfolio KPIs (try *chart it*). |
| 2 | How has Seattle's midweek occupancy changed compared with last year? | Midweek about 89% → 74%, while weekends hold. |
| 3 | Which corporate accounts produced the most room nights in Seattle, by month? | Northwind Software (now *Lost*) disappears about 6 months ago. |
| 4 | How is RevPAR tracking against budget by property for the last 3 months? | Seattle about 12% under budget. |
| 5 | What is the booking channel mix and commission cost at Scottsdale compared with last year? | ADR up about 12%, but OTA share up from about 13% to 22%, so commissions rise. |
| 6 | Which channels have the highest cancellation rate? | OTA bookings cancel about 2× as often (about 24% vs 11% on the brand website). |
| 7 | Show Denver's daily occupancy and ADR for the last 6 weeks | The city-wide conference: sold out at about 1.6× normal ADR. |
| 8 | What is the food cost percentage by outlet by month? | **Cross-system** (SAP B1 ÷ Simphony): steakhouse food cost about 29% → 34%. |
| 9 | Show the menu engineering analysis for Pike & Pine Steakhouse | Stars, plowhorses, puzzles and dogs: which steaks to reprice. |
| 10 | What is the labor cost per cover by outlet by month? | In-room dining at Scottsdale up from about $17 to $25 per cover as orders fall. |

---

## Saved threads: graded questions and forecasts

Besides the scripted demo above, each ModelSet has 12 ready-answered threads in
its sidebar: 3 easy, 4 medium and 3 complex questions, plus 2 forecasts. Open
one to show a finished answer instantly, or use them to show the range of
questions KDAPT handles, from a simple count to multi-table comparisons
(Hospitality's complex questions join Opera, Simphony and SAP B1).

**Forecasts:** a forecast thread's answer is one date column and one number per
period. Open its **Forecast** tab: KDAPT detects the frequency and suggests a
horizon, and the forecast (ARIMA, exponential smoothing and Prophet, with an
80% range) takes a few seconds. The threads already have one forecast run, so
the fan chart appears straight away. To forecast live, ask the same kind of
question ("Show ... for each complete month/week ...") and open the tab.


**Manufacturing (Dynamics AX)**

| Level | Question |
|---|---|
| Easy | How many production orders did we finish each month this year? |
| Easy | Who are our top 10 customers by sales over the last 12 months? |
| Easy | Which items are below safety stock right now? |
| Medium | What is the average production delay in days by product family over the last 6 months? |
| Medium | What were the top downtime reasons by work center over the last 3 months, in hours? |
| Medium | Which receipt inspections failed in the last 90 days, by vendor and defect type? |
| Medium | How much did we spend with each vendor over the last 12 months, and how many purchase orders did we place? |
| Complex | For each product family, compare standard cost with actual production cost per good unit over the last 6 months, with the variance percentage |
| Complex | Which open sales order lines due to ship in the next 4 weeks are for items whose available inventory (physical minus reserved) is less than the quantity ordered? |
| Complex | Rank vendors over the last 6 months by on-time delivery rate, inspection pass rate and purchase spend |
| Forecast (monthly, next 6) | Show total shipped sales revenue for each complete month over the last 24 months, excluding the current month |
| Forecast (weekly, next 12) | Show total good units produced per week for each of the last 100 complete weeks |

**Wholesale (Sage)**

| Level | Question |
|---|---|
| Easy | How many active products do we have in each product group? |
| Easy | What were total sales by month for the last 12 months? |
| Easy | List our suppliers by country with their production and transit lead times |
| Medium | Who are our top 10 customers by sales this year, and what share of total sales does each represent? |
| Medium | What is the receiving reject rate by supplier over the last 6 months? |
| Medium | Show stock on hand and stock value by warehouse and product group |
| Medium | How many open order lines are past their promised delivery date, by customer channel, and what is their value? |
| Complex | Compare the demand forecast for the next 13 weeks with actual sales in the same weeks last year, by product group |
| Complex | Show receivables aging by customer: current, 1-30, 31-60, 61-90 and over 90 days overdue |
| Complex | Which SKUs have a recommended supplier different from their preferred supplier, and what is the cost difference of switching? |
| Forecast (weekly, next 13) | Show total units sold per week from the weekly sales history, for all complete weeks |
| Forecast (monthly, next 6) | Show despatched sales revenue for each complete month over the last 3 years, excluding the current month |

**Retail (SAP Business One)**

| Level | Question |
|---|---|
| Easy | What were net sales by month for the last 12 months? |
| Easy | How many stores do we have in each state and region? |
| Easy | What are the top 10 colors by units sold in the last 3 months? |
| Medium | What is the average transaction value and units per transaction by store over the last 4 weeks? |
| Medium | What share of sales came from the webstore versus physical stores each month this year? |
| Medium | What are the most common return reasons by category over the last 6 months? |
| Medium | Show units delivered and average cost per unit for each vendor over the last 6 months |
| Complex | Which stores' net sales changed most in the last 13 weeks versus the same 13 weeks last year, and how did their transaction counts and average basket change? |
| Complex | What are the weeks of supply by category, using stock on hand divided by average weekly units sold over the last 4 weeks? |
| Complex | How much revenue did markdowns and promotions each cost us by category over the last 6 months? |
| Forecast (weekly, next 12) | Show total net sales per week for each of the last 100 complete weeks |
| Forecast (daily, next 30) | Show the number of webstore orders per day for the last 365 days, excluding today |

**Hospitality (Opera + Simphony + SAP B1)**

| Level | Question |
|---|---|
| Easy | How many rooms does each property have, by room type? |
| Easy | What was total room revenue by property by month this year? |
| Easy | What are the top 10 menu items by revenue in the last 3 months, and which outlet sells each one? |
| Medium | What is the average length of stay and booking lead time by market segment? |
| Medium | What were the average covers per check and average check total by meal period for each outlet last month? |
| Medium | What percentage of reservations were cancelled or no-shows, by property, over the last 6 months? |
| Medium | Which vendors did we spend the most with in SAP B1 over the last 6 months, by property? |
| Complex | What is the year-over-year change in room revenue by property and market segment for the last 90 days? |
| Complex | How much do in-house hotel guests spend in our restaurants per occupied room night, by property, over the last 3 months? |
| Complex | What is the theoretical food cost of each Pike & Pine Steakhouse menu item, from its recipe and ingredient average prices, compared with its menu price? |
| Forecast (daily, next 30) | Show total occupied rooms across all properties per day for the last 365 days, excluding today and future dates |
| Forecast (weekly, next 12) | Show total food and beverage revenue across all outlets per week for each of the last 100 complete weeks |

To refresh them (for example after a rebuild for a new demo date), run
`python build_demo.py --steps threads`. It replaces earlier copies of the same
questions, runs the forecasts and writes the SQL, the first rows, the answer
text and the forecast status of each to `output/demo_threads_<industry>.json`.
A full rebuild includes this step.

---

## Before the demo

1. Rebuild the data for the demo date, the day before (about 45 minutes in all):
   ```powershell
   cd C:\KDAPT\NewMultiModel\DBaccess
   python build_demo.py --as-of 2026-11-20 --reset
   ```
   This regenerates all four industries, reruns wholesale planning,
   redeploys, reseeds the knowledge, asks every demo question and recreates
   the saved threads. The last lines print the result per industry, for
   example `mfg 10/10, wholesale 10/10, ...`.
   Every generator also checks that its storylines landed. If one didn't, the
   build stops and the existing data is left untouched.
2. Sign in once and ask the first question of each industry to warm up the AI service.
3. Keep `DBaccess/output/demo_check_<industry>.json` handy: it has the SQL and
   the first rows of every demo answer.

The numbers above are from the 2026-11-14 build. A different `--as-of` moves
the dates but keeps the stories.
