# KDAPT Supply Planning Engine

The planning engine turns ERP data (stock, sales, purchase orders, shipments,
factories, raw materials) into a supply plan: a demand forecast for every SKU,
a week-by-week stock projection, order recommendations with the best factory
for each, a factory scorecard, and a list of red flags. Its outputs are plain
database tables, so the **Supply Chain Control Tower** page and KDAPT's
natural-language Q&A both read the same numbers.

> Current state: built for the Ultimate Products demo on synthetic Sage 200-style
> data (`KDAPT_AX2014_DB_v3`). The engine itself is data-source agnostic as long
> as the input tables below are populated (see [Production notes](#production-notes)).

## Contents

1. [How it fits together](#how-it-fits-together)
2. [The tables](#the-tables)
3. [What a planning run does](#what-a-planning-run-does)
4. [Planning parameters](#planning-parameters)
5. [How it is run and used](#how-it-is-run-and-used)
6. [How often to run it](#how-often-to-run-it)
7. [Production notes](#production-notes)
8. [Code map and operations](#code-map-and-operations)

---

## How it fits together

```
 Sage 200 (SQL Server)                     KDAPT
 ─────────────────────        ┌──────────────────────────────────────────────┐
 stock, sales orders,  import │  schema sage        planning      schema     │
 purchase orders,      ─────► │  (ERP inputs) ────► engine ─────► kdapt_plan │
 receipts, suppliers   nightly│      ▲              (supply-        (plan    │
                              │      │               planner)      outputs)  │
                              │      │                 ▲              │      │
                              │  planning_parameter ───┘              │      │
                              │  (business rules, editable)           ▼      │
                              │        Control Tower page  ◄──── dashboard   │
                              │        KDAPT Ask (Q&A)     ◄──── ModelSet    │
                              └──────────────────────────────────────────────┘
```

* **Inputs** live in schema `sage` (ERP data, written by the import, or by the
  demo generator today) plus one engine-owned table, `kdapt_plan.planning_parameter`.
* **Outputs** live in schema `kdapt_plan`. Each run rebuilds them in one
  transaction, so readers never see a half-written plan.
* **Consumers**:
  * the Control Tower page (`/home/supply-chain`), which reads via the
    `supply-planner` service;
  * KDAPT Ask, through the "Supply Chain" ModelSet, which includes both schemas.
    Its Instructions and example queries teach the AI the same definitions the
    engine uses (weeks of supply, shortage, in transit, …).

## The tables

### Inputs: schema `sage` (17 tables)

Shaped like Sage 200 (stock, POP = purchase order processing, SOP = sales order
processing, PL = purchase ledger, SL = sales ledger), with simplified,
lower-case names so generated SQL is reliable.

| Group | Tables | Used by the engine for |
|---|---|---|
| Items | `stock_item`, `product_group` | SKU master, lifecycle (Active / New / Discontinued), ABC class, carton quantity, cost and price; product-group seasonality |
| Stock | `warehouse`, `warehouse_item` | On hand and allocated per warehouse; Sage's static reorder level (compared against, not used to plan) |
| Demand | `sl_customer_account`, `sop_order`, `sop_order_line` | Weekly demand history (despatched lines); confirmed future demand (open lines) |
| Supply | `pop_order`, `pop_order_line`, `pop_shipment` | Open supply and its expected arrival; pipeline stage (on order vs in transit); container delays |
| Factories | `pl_supplier_account`, `stock_item_supplier`, `pop_receipt` | Approved factories per SKU with price, minimum order quantity (MOQ), lead time; capacity; on-time and quality history from receipts |
| Raw materials | `raw_material`, `raw_material_price`, `stock_item_material`, `supplier_material_stock` | Material content per SKU, price trend, each factory's material stock status |

### Outputs: schema `kdapt_plan` (10 tables)

| Table | Grain | Salient features |
|---|---|---|
| `planning_parameter` | one row per rule | **The business-rules contract.** Edited in the Control Tower (or by SQL); kept across runs. Also holds the plan's "today" (`as_of_date_yyyymmdd`). |
| `planning_run` | one row per run | Audit log: when, triggered by whom, parameter snapshot (JSON), status and flag counts. Kept across runs; not in the ModelSet. |
| `sales_history_weekly` | SKU × week | Actual demand per complete week — the forecast's input, materialised so history is queryable cheaply. Rewritten only when the history changed. |
| `demand_forecast` | SKU × week (26) | Forecast units, 80% range (`lower_80_units`, `upper_80_units`), confirmed orders (`committed_units`), and the demand the plan uses (`planned_demand_units` = the larger of forecast and confirmed). |
| `projected_stock` | SKU × week (26) | Opening, inbound, demand, closing stock and safety stock per week; flags for below-safety and stockout. Closing can go **negative** = unmet demand (backorder). |
| `sku_plan` | SKU | **The one-row-per-SKU summary** most questions start from: on hand / in transit / on order, values, weeks of supply, safety stock, reorder point, stockout week, `weeks_until_stockout`, worst shortfall, plan status, forecast accuracy, and whether Sage's reorder level would have triggered. |
| `order_recommendation` | SKU needing an order | Quantity, need-by and order-by dates, `days_until_order_by` (negative = overdue), urgency, recommended / preferred / alternative factory, cost, plain-English action. |
| `supplier_option_score` | SKU × approved factory | Every sourcing option with its five component scores, whether it can meet the need date, and its rank. Explains *why* a factory was recommended. |
| `supplier_scorecard` | factory | On-time (12 months, last 26 weeks, change), lateness, reject rate, capacity used, raw-material status, open and in-transit value, delayed containers, overall score, risk level. |
| `risk_flag` | flag | Red flags with type, severity (High / Medium / Low), a plain-English message, the SKU / factory / container it concerns, and value at risk. |

Design choices that matter:

* **Rebuilt, not updated.** Every run drops and recreates the eight output
  tables (all except `planning_parameter` and `planning_run`) inside one
  transaction. The plan is always internally consistent.
* **Foreign keys back to `sage`.** Output tables reference `sage.stock_item`,
  `sage.pl_supplier_account` and `sage.pop_shipment`, so KDAPT detects the joins
  automatically when the tables are added to a ModelSet.
* **Question-friendly columns.** `weeks_until_stockout` and `days_until_order_by`
  exist so "in the next 4 weeks" / "overdue" questions need no date arithmetic.
  `action` and `risk_flag.message` are written for people.
* **Plain values, GBP.** Money is in GBP; quantities in units; weeks start on Monday.

## What a planning run does

A run takes ~30 s for 1,000 SKUs in the demo setup, of which **~0.4 s is
computation**; the rest is moving data over a slow link to the database server
(see [Production notes](#production-notes)).

### 1. Load inputs (one database round trip)

All inputs come back as a single JSON result. Weekly sales arrive pre-aggregated
as one compact array per SKU, and factory delivery performance is aggregated in
the database rather than downloading every receipt.

### 2. Forecast weekly demand per SKU

* **History:** complete weeks of despatched sales-order quantity, by order week.
* **Seasonality:** a 52-week index per *product group* (pooled across all SKUs
  in the group, lightly smoothed). Pooling makes seasonality reliable even for
  slow movers and SKUs with short history.
* **Level and trend:** damped Holt exponential smoothing on the seasonally
  adjusted series of each SKU (α = 0.25, β = 0.05, damping φ = 0.90), starting
  from the SKU's launch week.
* **Forecast:** level + damped trend, times the seasonal index of each future
  week, for `planning_horizon_weeks` weeks.
* **80% range:** ±1.28 × recent forecast error, scaled by seasonality and widening
  with the horizon. When summed across SKUs, ranges are combined in quadrature
  (square root of summed squares), not added.
* **Lifecycle:** discontinued SKUs are forecast at zero.
* **Accuracy:** the model is refitted without the last 13 weeks and scored on
  those weeks in 4-week buckets (WAPE). Reported as `forecast_wape_pct`; accuracy
  = 100 − WAPE. Demo result: 67% overall, 71% for A items.

### 3. Planned demand

For each future week, planned demand = the larger of the forecast and the
quantity already confirmed on open sales orders ("forecast consumption"), so
large confirmed orders are never under-planned.

### 4. Project stock week by week

```
closing(week) = opening + inbound(week) − planned demand(week)
```

Opening stock in week 1 is total on hand. Inbound is every open purchase-order
line at its **expected** arrival week (container delays already applied;
past-due lines land in week 1). Closing stock may go negative: that is unmet
demand carried as a backorder.

### 5. Stock policy per SKU

| Figure | Formula |
|---|---|
| Lead time (LT) | Preferred factory's production + transit days, in weeks |
| Safety stock | z(service level) × forecast error × seasonal index over LT+R × √(LT + R), where R = review period |
| Reorder point | Planned demand over the next ⌈LT + R⌉ weeks + safety stock |
| Weeks of supply | (on hand + in transit + on order) ÷ average planned weekly demand, next 13 weeks |
| Weeks of supply on hand | on hand ÷ the same average |
| Projected stockout | First week closing stock < 0 (`weeks_until_stockout` counts from this week = 0) |

### 6. Recommend orders

For every active SKU whose projected stock falls below safety stock within the
horizon:

1. **Need-by** = the first week projected stock dips below safety stock.
2. **Quantity** = enough to stay at or above safety stock through
   `order_cover_weeks` weeks after the need-by date, then raised to the factory's
   MOQ and rounded up to whole cartons.
3. **Factory** = the highest-scoring approved factory (step 7).
4. **Order-by** = need-by − that factory's lead time.
5. **Urgency:** *Expedite* if order-by has already passed, *Order this week*
   (≤ 7 days), *Order within 2 weeks* (≤ 14 days), otherwise *Planned*.

### 7. Score every factory for every SKU

Each approved factory gets five component scores between 0 and 1:

| Component | Score |
|---|---|
| Price | cheapest price for the SKU ÷ this factory's price |
| Lead time | shortest lead time for the SKU ÷ this factory's lead time |
| On-time | factory on-time rate, half last 26 weeks, half last 12 months (on time = received within `on_time_tolerance_days` of promise) |
| Quality | 1 − reject rate ÷ 5% (5% rejects or worse scores 0) |
| Raw material | the worst status of this SKU's materials at this factory: OK 1.0, Low 0.6, Critical 0.15 (unknown 0.8) |

**Total** = weighted average of the five (the `weight_*` parameters), × a
lateness penalty of 8% per week the factory would arrive after the need date
(capped at 50%), × 0.9 if the factory's capacity over the next 13 weeks is more
than 90% committed, then scaled to 0–100. Rank 1 is recommended. When it isn't
the current preferred factory, the recommendation is marked as a switch.

### 8. Classify each SKU (`plan_status`)

Checked in this order:

| Status | Rule |
|---|---|
| Discontinued | lifecycle status is Discontinued |
| Critical | projected to run out before *any* approved factory could deliver a new order |
| At Risk | an order is needed and is already overdue (urgency Expedite) |
| Order Now | an order is due within 2 weeks |
| Excess | more than `excess_cover_weeks` of stock physically on hand |
| Healthy | everything else (including orders planned further out) |

### 9. Score factories (`supplier_scorecard`)

On-time (12 months, last 26 weeks vs the prior year), average days late, reject
rate, capacity used, worst raw-material status, open and in-transit value,
delayed containers. **Overall score** = 50% on-time + 30% quality + 20% raw
material. **Risk level**: High if on-time fell by `supplier_decline_points` or
more (with at least 10 recent receipts) or a material is Critical; Medium if a
container is delayed, a material is Low, or 12-month on-time is below 85%;
otherwise Low.

### 10. Raise red flags (`risk_flag`)

| Flag | Severity | Raised when |
|---|---|---|
| STOCKOUT_RISK | High | SKU is Critical |
| REORDER_OVERDUE | High | order-by date has passed |
| SHIPMENT_DELAYED | High if it carries at-risk SKUs, else Medium | container ≥ `late_shipment_days` late |
| SUPPLIER_ON_TIME_DECLINE | High | on-time fell ≥ `supplier_decline_points` (≥ 10 recent receipts) |
| SUPPLIER_MATERIAL_SHORTAGE | High (Critical) / Medium (Low) | factory's raw-material stock is Low or Critical |
| MATERIAL_PRICE_RISE | Medium | material price up ≥ `material_price_rise_pct` over 3 months |
| SINGLE_SOURCE | Medium | A-class SKU with only one approved factory |
| DISCONTINUED_ON_ORDER | Medium | discontinued SKU still on order or in transit |
| SAGE_REORDER_MISSED | Medium | SKU is Critical / At Risk but on hand is above Sage's static reorder level, so Sage would raise no alert |
| EXCESS_STOCK | Low | SKU is Excess |

### 11. Write outputs and log the run

One DDL batch rebuilds the output tables, each is bulk-loaded with `COPY`, a
`planning_run` row is written, and the transaction commits.

## Planning parameters

`kdapt_plan.planning_parameter` is where a customer's own rules plug in. Change
a value (Control Tower → **Planning parameters**, or SQL) and re-run.

| Parameter | Default | Effect |
|---|---|---|
| `service_level` | 0.95 | Target cycle service level → z-score in safety stock. Higher = more safety stock, earlier orders. |
| `review_period_weeks` | 2 | How often purchasing reviews; part of safety stock and reorder point. |
| `planning_horizon_weeks` | 26 | Forecast and projection length. |
| `order_cover_weeks` | 8 | Weeks of demand a new order should cover after it lands (drives order size). |
| `excess_cover_weeks` | 26 | Weeks of stock on hand above which a SKU is Excess. |
| `late_shipment_days` | 7 | Container delay that raises a red flag. |
| `on_time_tolerance_days` | 3 | Grace period for a receipt to count as on time. |
| `supplier_decline_points` | 15 | On-time drop (points) that flags a factory. |
| `material_price_rise_pct` | 15 | 3-month raw-material price rise that raises a flag. |
| `weight_price` | 0.30 | Factory score weight: price. |
| `weight_lead_time` | 0.20 | Factory score weight: lead time. |
| `weight_on_time` | 0.25 | Factory score weight: on-time history. |
| `weight_quality` | 0.15 | Factory score weight: quality. |
| `weight_material` | 0.10 | Factory score weight: raw-material availability. |
| `as_of_date_yyyymmdd` | load date | The plan's "today". Set by the data load; not shown in the UI. |

Weights are normalised, so they need not sum to 1. Rules that are formulas
rather than numbers (a customer's own safety-stock or lead-time logic) are
changed in `app/planner.py`; each step above is a separate, commented block.

## How it is run and used

| Way | Command / action | When |
|---|---|---|
| Control Tower | **Re-run plan**, or **Save & re-plan** in Planning parameters | Interactive, after a parameter change or an event |
| Service API | `POST /v1/run` on `supply-planner` (internal port 8200), via wren-ui `POST /api/v1/supply_chain/run` | Schedulers, integrations |
| Command line | `python DBaccess/supply_chain/run_planning.py --db KDAPT_AX2014_DB_v3` | Development, batch jobs |

Service endpoints (all `POST` with the active ModelSet's `connectionUrl`, which
wren-ui adds; the service stores no credentials):

| Endpoint | Returns |
|---|---|
| `/v1/dashboard` | Everything the Control Tower shows, in one payload, cached until the next run |
| `/v1/sku` | One SKU's history, forecast, projection, inbound orders, factory options, materials, flags |
| `/v1/parameters`, `/v1/parameters/update` | Read / change planning parameters |
| `/v1/run` | Runs the engine (one at a time), then pre-loads the dashboard cache |

After a run, **no KDAPT redeploy is needed**: the ModelSet points at the same
tables and columns, so Q&A answers from the new plan immediately. A redeploy
(Modeling → sync the model) is only needed if output **columns** change.

## How often to run it

**Recommended: once a day, straight after the nightly Sage import, plus on
demand.**

* **Daily, after the import.** The inputs that move day to day are stock on
  hand, new sales and purchase orders, receipts, and container ETAs. Running
  after each import keeps shortages, order-by dates and red flags current. Order
  urgency is measured in days ("order this week"), so the plan should never be
  more than a day old.
* **On demand.** After changing parameters, after a significant event (a large
  order, a container delay, a factory problem), or during a planning meeting
  to test "what if".
* **Weekly is the minimum.** The forecast works in weekly buckets, so a weekly
  run is the floor. It would miss mid-week delays and leave order-by dates up
  to six days stale.
* **More often than daily** adds nothing until the inputs refresh more often.
  The engine only sees what the import has loaded.

Cost is small: computation scales roughly linearly with SKUs (about 3 s for
6,000), and a run on a normally connected database should take well under a
minute. Runs are serialised by the service; a second request while one is
running is refused with HTTP 409.

**Not built yet:** a scheduler. Options, simplest first: a nightly `cron` /
Windows Task Scheduler call to `POST /v1/run` right after the import job; or
trigger the run from the import job itself when it finishes.

## Production notes

* **Data source.** The demo reads synthetic Sage-style tables in PostgreSQL. In
  production the Sage → SQL import must populate the `sage` tables (or the
  engine's input queries in `load_inputs()` are pointed at the customer's real
  table and column names). Lead times, MOQs and factory prices often live in
  spreadsheets rather than Sage; those need a load path too.
* **Database link.** From the Docker network to the demo server, each round
  trip costs ~0.5 s and bulk downloads run at ~145 KB/s. The engine and service
  therefore use one round trip per screen and per input load, pooled
  connections and a per-run cache. With a co-located database, runs and first
  loads are much faster.
* **Forecast method.** Deliberately simple, fast and explainable. Candidates
  when real data is available: intermittent-demand methods for slow movers,
  promotion and event uplift, new-product forecasts by analogy, and machine-
  learning models from the existing `darts-prediction` service for A items.
* **Simplifications to know about.** Safety stock uses forecast error but not
  lead-time variability. Warehouses are planned as one pool. Factory capacity is
  checked per factory, not allocated across competing SKUs. Orders aren't
  consolidated to fill containers or meet a factory-level MOQ. All money is GBP.
* **Security.** The Control Tower routes don't do their own login check yet.
  That is fine in anonymous mode; add a permission check before enabling
  `AUTH_REQUIRED`.

## Code map and operations

| Path | What it is |
|---|---|
| `supply-planner/app/planner.py` | The engine: `load_inputs()`, `forecast()`, `run_plan()`, `write_outputs()` and the output DDL |
| `supply-planner/app/dashboard.py` | Read queries for the Control Tower (one JSON query per screen) |
| `supply-planner/app/main.py` | FastAPI service: endpoints, connection pool, run lock, dashboard cache |
| `docker/docker-compose.yaml` | `supply-planner` service (internal only) and the `SUPPLY_PLANNER_ENDPOINT` setting for wren-ui |
| `wren-ui/src/pages/api/v1/supply_chain/[action].ts` | Proxy from the page to the service, adding the ModelSet's connection |
| `wren-ui/src/components/pages/home/supplyChain/` | Control Tower page, charts, SKU drawer, parameters drawer |
| `DBaccess/supply_chain/` | Demo data generator, CLI run, ModelSet setup and knowledge seeding (see its README) |

Rebuild the demo from scratch: see `DBaccess/supply_chain/README.md`.

Common issues:

| Symptom | Cause / fix |
|---|---|
| Control Tower says "No supply plan for this ModelSet" | Wrong ModelSet selected (choose **Supply Chain**), or no run yet: run the engine |
| First page load takes ~12 s | Cold cache after a service restart; later loads are < 1 s. Open the page once before a demo. |
| "A planning run is already in progress" | Runs are one at a time; wait for the current one (~30 s) |
| Q&A doesn't know a new output column | Columns changed: sync the model in Modeling (or `updateModel`) and deploy |
| Dates look a year off | `as_of_date_yyyymmdd` is the data's "today"; regenerate the demo with a new `--as-of` |
