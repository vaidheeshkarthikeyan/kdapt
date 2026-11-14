"""
Generate the Manufacturing demo dataset (Dynamics AX 2012-style, schema ax_mfg).

Company: Ridgeline Flow Systems, Dayton OH (pumps, valves, pump & motor
packages). ~226 finished goods with 3-level BOMs (package -> pump -> phantom
subassemblies -> purchased castings/bar/seals/bearings), 14 work centers,
~2 years of sales, production, shop-floor and purchasing history up to
--as-of plus ~8 weeks of scheduled work. Table and field names follow AX 2012
(InventTable, BOM, Route, WrkCtrTable, ProdTable, ProdRoute, ProdJournalRoute,
...) written in snake_case. All money USD.

Cause and effect is simulated, not painted on: castings are purchased for the
production orders that need them, so late castings delay those orders, and
late orders delay customer shipments.

Planted storylines (asserted at the end of every run):
  - CNC-04 scrap jumps from ~2% to ~7% in the last 8 weeks, error cause
    "Material - casting porosity", on castings from Great Lakes Castings lots
  - Great Lakes Castings on-time delivery collapses over the last 16 weeks
    (shortages; production orders "Waiting for castings")
  - the paint line (PNT-01) is the bottleneck: one shift since mid-August
    while an OEM order surge adds load -> ~96% utilization, late orders
  - 316 stainless steel up ~18% in 6 months: real cost > standard on SS items
  - Apex Fluid Systems (OEM) orders up sharply in the last 8 weeks

Usage:
    python generate.py --reset --as-of 2026-11-14
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_common.db import analyze, generator_transaction, load_tables  # noqa: E402
from demo_common.timeseries import monday, nb_sample, us_holidays  # noqa: E402
from catalog import (  # noqa: E402
    CASTING_VENDOR, CUSTOMERS, DOWNTIME_REASONS, FAMILIES, MATERIAL_INDEX, MATERIALS,
    OEM_SURGE_CUSTOMER, PACKAGE_PUMP, PRICE_INDEX, ROUTES, VENDORS, WORK_CENTERS,
)

SEED = 20261114
SCHEMA = "ax_mfg"
HISTORY_WEEKS = 104
FUTURE_WEEKS = 8
STORY_SCRAP_WEEKS = 8        # CNC-04 casting porosity
STORY_VENDOR_WEEKS = 16      # Great Lakes on-time collapse
STORY_PAINT_WEEKS = 13       # paint line on one shift
STORY_SURGE_WEEKS = 8        # Apex OEM surge
MATERIAL_SHARE, LABOR_SHARE, OVERHEAD_SHARE = 0.55, 0.30, 0.15

DDL = f"""
CREATE SCHEMA {SCHEMA};
COMMENT ON SCHEMA {SCHEMA} IS 'Synthetic Dynamics AX 2012-style manufacturing data for Ridgeline Flow Systems, a fictional US pump and valve maker (KDAPT demo). Money in USD.';

CREATE TABLE {SCHEMA}.invent_item_group (
    item_group_id   varchar(20) PRIMARY KEY,
    name            varchar(60) NOT NULL
);
CREATE TABLE {SCHEMA}.vend_table (
    vend_account     varchar(10) PRIMARY KEY,
    name             varchar(80) NOT NULL,
    city_state       varchar(40) NOT NULL,
    vend_group       varchar(30) NOT NULL,
    lead_time_days   integer NOT NULL,
    payment_terms    varchar(10) NOT NULL
);
CREATE TABLE {SCHEMA}.cust_table (
    cust_account     varchar(10) PRIMARY KEY,
    name             varchar(80) NOT NULL,
    cust_group       varchar(30) NOT NULL,
    state            varchar(2) NOT NULL,
    credit_max       numeric(12,2) NOT NULL,
    payment_terms    varchar(10) NOT NULL
);
CREATE TABLE {SCHEMA}.wrk_ctr_table (
    wrk_ctr_id                 varchar(10) PRIMARY KEY,
    name                       varchar(60) NOT NULL,
    wrk_ctr_group              varchar(20) NOT NULL,
    hourly_rate                numeric(8,2) NOT NULL,
    capacity_hours_per_week    numeric(6,1) NOT NULL
);
CREATE TABLE {SCHEMA}.invent_table (
    item_id              varchar(40) PRIMARY KEY,
    item_name            varchar(120) NOT NULL,
    item_type            varchar(10) NOT NULL,
    item_group_id        varchar(20) NOT NULL REFERENCES {SCHEMA}.invent_item_group(item_group_id),
    product_family       varchar(40),
    material             varchar(30),
    size_text            varchar(20),
    variant              varchar(20),
    unit_id              varchar(5) NOT NULL,
    std_cost             numeric(12,2) NOT NULL,
    sales_price          numeric(12,2),
    primary_vend_account varchar(10) REFERENCES {SCHEMA}.vend_table(vend_account),
    weight_lb            numeric(8,2)
);
CREATE TABLE {SCHEMA}.bom_table (
    bom_id      varchar(40) PRIMARY KEY,
    item_id     varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    name        varchar(120) NOT NULL,
    approved    boolean NOT NULL
);
CREATE TABLE {SCHEMA}.bom (
    bom_line_id   integer PRIMARY KEY,
    bom_id        varchar(40) NOT NULL REFERENCES {SCHEMA}.bom_table(bom_id),
    line_num      integer NOT NULL,
    item_id       varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    bom_qty       numeric(10,3) NOT NULL,
    bom_type      varchar(10) NOT NULL,
    scrap_pct     numeric(5,2) NOT NULL
);
CREATE TABLE {SCHEMA}.route_table (
    route_id    varchar(40) PRIMARY KEY,
    item_id     varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    name        varchar(120) NOT NULL
);
CREATE TABLE {SCHEMA}.route (
    route_line_id        integer PRIMARY KEY,
    route_id             varchar(40) NOT NULL REFERENCES {SCHEMA}.route_table(route_id),
    opr_num              integer NOT NULL,
    wrk_ctr_id           varchar(10) NOT NULL REFERENCES {SCHEMA}.wrk_ctr_table(wrk_ctr_id),
    setup_hours          numeric(6,2) NOT NULL,
    run_hours_per_unit   numeric(8,4) NOT NULL
);
CREATE TABLE {SCHEMA}.wrk_ctr_capacity (
    wrk_ctr_id        varchar(10) NOT NULL REFERENCES {SCHEMA}.wrk_ctr_table(wrk_ctr_id),
    week_start        date NOT NULL,
    available_hours   numeric(6,1) NOT NULL,
    shifts            integer NOT NULL,
    PRIMARY KEY (wrk_ctr_id, week_start)
);
CREATE TABLE {SCHEMA}.material_price_index (
    material_code   varchar(10) NOT NULL,
    material_name   varchar(40) NOT NULL,
    price_month     date NOT NULL,
    price_per_lb    numeric(8,3) NOT NULL,
    index_value     numeric(6,1) NOT NULL,
    PRIMARY KEY (material_code, price_month)
);
CREATE TABLE {SCHEMA}.sales_table (
    sales_id              varchar(12) PRIMARY KEY,
    cust_account          varchar(10) NOT NULL REFERENCES {SCHEMA}.cust_table(cust_account),
    order_date            date NOT NULL,
    requested_ship_date   date NOT NULL,
    sales_status          varchar(15) NOT NULL
);
CREATE TABLE {SCHEMA}.sales_line (
    sales_line_id         integer PRIMARY KEY,
    sales_id              varchar(12) NOT NULL REFERENCES {SCHEMA}.sales_table(sales_id),
    line_num              integer NOT NULL,
    item_id               varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    qty_ordered           integer NOT NULL,
    sales_price           numeric(12,2) NOT NULL,
    line_amount           numeric(14,2) NOT NULL,
    confirmed_ship_date   date NOT NULL,
    shipped_date          date,
    line_status           varchar(15) NOT NULL
);
CREATE TABLE {SCHEMA}.prod_table (
    prod_id          varchar(12) PRIMARY KEY,
    item_id          varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    bom_id           varchar(40) NOT NULL REFERENCES {SCHEMA}.bom_table(bom_id),
    route_id         varchar(40) NOT NULL REFERENCES {SCHEMA}.route_table(route_id),
    qty_sched        integer NOT NULL,
    qty_good         integer NOT NULL,
    qty_error        integer NOT NULL,
    sched_start      date NOT NULL,
    sched_end        date NOT NULL,
    real_start       date,
    finished_date    date,
    prod_status      varchar(25) NOT NULL,
    est_cost         numeric(14,2) NOT NULL,
    real_cost        numeric(14,2),
    delay_days       integer,
    delay_reason     varchar(60)
);
CREATE TABLE {SCHEMA}.prod_route (
    prod_route_id        integer PRIMARY KEY,
    prod_id              varchar(12) NOT NULL REFERENCES {SCHEMA}.prod_table(prod_id),
    opr_num              integer NOT NULL,
    wrk_ctr_id           varchar(10) NOT NULL REFERENCES {SCHEMA}.wrk_ctr_table(wrk_ctr_id),
    setup_hours          numeric(8,2) NOT NULL,
    run_hours_planned    numeric(10,2) NOT NULL,
    from_date            date NOT NULL,
    to_date              date NOT NULL
);
CREATE TABLE {SCHEMA}.vend_purch_lot (
    invent_batch_id   varchar(40) PRIMARY KEY,
    vend_account      varchar(10) NOT NULL REFERENCES {SCHEMA}.vend_table(vend_account),
    item_id           varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    received_date     date NOT NULL
);
CREATE TABLE {SCHEMA}.prod_journal_route (
    journal_line_id   integer PRIMARY KEY,
    prod_id           varchar(12) NOT NULL REFERENCES {SCHEMA}.prod_table(prod_id),
    opr_num           integer NOT NULL,
    wrk_ctr_id        varchar(10) NOT NULL REFERENCES {SCHEMA}.wrk_ctr_table(wrk_ctr_id),
    trans_date        date NOT NULL,
    hours             numeric(10,2) NOT NULL,
    hours_planned     numeric(10,2) NOT NULL,
    qty_good          integer NOT NULL,
    qty_error         integer NOT NULL,
    error_cause       varchar(40),
    invent_batch_id   varchar(40) REFERENCES {SCHEMA}.vend_purch_lot(invent_batch_id)
);
CREATE TABLE {SCHEMA}.prod_journal_prod (
    journal_line_id   integer PRIMARY KEY,
    prod_id           varchar(12) NOT NULL REFERENCES {SCHEMA}.prod_table(prod_id),
    trans_date        date NOT NULL,
    qty_good          integer NOT NULL,
    qty_error         integer NOT NULL
);
CREATE TABLE {SCHEMA}.wrk_ctr_downtime (
    downtime_id    integer PRIMARY KEY,
    wrk_ctr_id     varchar(10) NOT NULL REFERENCES {SCHEMA}.wrk_ctr_table(wrk_ctr_id),
    start_date     date NOT NULL,
    hours          numeric(6,2) NOT NULL,
    reason         varchar(30) NOT NULL
);
CREATE TABLE {SCHEMA}.purch_table (
    purch_id        varchar(12) PRIMARY KEY,
    vend_account    varchar(10) NOT NULL REFERENCES {SCHEMA}.vend_table(vend_account),
    order_date      date NOT NULL,
    purch_status    varchar(15) NOT NULL
);
CREATE TABLE {SCHEMA}.purch_line (
    purch_line_id     integer PRIMARY KEY,
    purch_id          varchar(12) NOT NULL REFERENCES {SCHEMA}.purch_table(purch_id),
    line_num          integer NOT NULL,
    item_id           varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    prod_id           varchar(12) REFERENCES {SCHEMA}.prod_table(prod_id),
    qty_ordered       integer NOT NULL,
    qty_received      integer NOT NULL,
    purch_price       numeric(12,2) NOT NULL,
    line_amount       numeric(14,2) NOT NULL,
    confirmed_delivery_date  date NOT NULL,
    received_date     date,
    invent_batch_id   varchar(40) REFERENCES {SCHEMA}.vend_purch_lot(invent_batch_id),
    line_status       varchar(15) NOT NULL
);
CREATE TABLE {SCHEMA}.invent_quality_order_table (
    quality_order_id   varchar(12) PRIMARY KEY,
    reference_type     varchar(12) NOT NULL,
    item_id            varchar(40) NOT NULL REFERENCES {SCHEMA}.invent_table(item_id),
    vend_account       varchar(10) REFERENCES {SCHEMA}.vend_table(vend_account),
    purch_line_id      integer REFERENCES {SCHEMA}.purch_line(purch_line_id),
    prod_id            varchar(12) REFERENCES {SCHEMA}.prod_table(prod_id),
    invent_batch_id    varchar(40) REFERENCES {SCHEMA}.vend_purch_lot(invent_batch_id),
    test_group         varchar(30) NOT NULL,
    test_date          date NOT NULL,
    qty_sampled        integer NOT NULL,
    qty_failed         integer NOT NULL,
    result             varchar(5) NOT NULL,
    defect_type        varchar(40)
);
CREATE TABLE {SCHEMA}.invent_sum (
    item_id               varchar(40) PRIMARY KEY REFERENCES {SCHEMA}.invent_table(item_id),
    physical_inventory    integer NOT NULL,
    reserved_physical     integer NOT NULL,
    on_order              integer NOT NULL,
    safety_stock          integer NOT NULL,
    last_count_date       date NOT NULL
);
CREATE INDEX ix_mfg_sales_line_item ON {SCHEMA}.sales_line(item_id);
CREATE INDEX ix_mfg_prod_item ON {SCHEMA}.prod_table(item_id);
CREATE INDEX ix_mfg_prod_route_prod ON {SCHEMA}.prod_route(prod_id);
CREATE INDEX ix_mfg_jr_prod ON {SCHEMA}.prod_journal_route(prod_id);
CREATE INDEX ix_mfg_jr_wc_date ON {SCHEMA}.prod_journal_route(wrk_ctr_id, trans_date);
CREATE INDEX ix_mfg_purch_line_item ON {SCHEMA}.purch_line(item_id);
"""

COMMENTS = f"""
COMMENT ON TABLE {SCHEMA}.invent_item_group IS 'Item groups: Pumps, Valves, Packages (finished goods), Subassemblies (phantom), Castings, Bar & Plate, Seals, Bearings, Motors, Fasteners, Coatings, Packaging.';
COMMENT ON TABLE {SCHEMA}.vend_table IS 'Vendors (suppliers): foundries, bar stock, motors, seals, bearings, coatings, packaging.';
COMMENT ON TABLE {SCHEMA}.cust_table IS 'Customers: OEMs, distributors, EPC contractors, municipal utilities, oil & gas and process plants.';
COMMENT ON TABLE {SCHEMA}.wrk_ctr_table IS 'Work centers (machines/cells) with hourly cost rate and nominal capacity hours per week (2 shifts = 80 h).';
COMMENT ON TABLE {SCHEMA}.wrk_ctr_capacity IS 'Available hours per work center per week (work calendar: shifts, holidays). Utilization % = SUM(prod_journal_route.hours) for the week / available_hours * 100.';
COMMENT ON TABLE {SCHEMA}.invent_table IS 'Items (InventTable): item_type BOM = manufactured finished good, Phantom = subassembly exploded into its parent, Item = purchased component. std_cost = standard unit cost; sales_price = list price for finished goods.';
COMMENT ON TABLE {SCHEMA}.bom_table IS 'Bill of materials headers, one per manufactured or phantom item.';
COMMENT ON TABLE {SCHEMA}.bom IS 'Bill of materials lines: component item and quantity per parent unit. bom_type Phantom lines explode further (multi-level BOM).';
COMMENT ON TABLE {SCHEMA}.route_table IS 'Production routes (one per finished good).';
COMMENT ON TABLE {SCHEMA}.route IS 'Route operations: operation number, work center, setup hours and run hours per unit.';
COMMENT ON TABLE {SCHEMA}.material_price_index IS 'Monthly raw material price per lb and index (100 = price one year before the planning date) for 316 stainless steel, carbon steel, ductile iron, gray cast iron and copper.';
COMMENT ON TABLE {SCHEMA}.sales_table IS 'Sales order headers.';
COMMENT ON TABLE {SCHEMA}.sales_line IS 'Sales order lines: qty, price, line amount, confirmed ship date and actual shipped date. On-time delivery = shipped_date <= confirmed_ship_date. line_status Open order = not shipped yet.';
COMMENT ON TABLE {SCHEMA}.prod_table IS 'Production orders: scheduled qty, good and scrapped (qty_error) qty, scheduled vs actual dates, status, estimated (standard) vs realized cost, and the main delay reason. prod_status Scheduled/Released/Started are open; Reported as finished/Ended are complete. Late = finished_date > sched_end.';
COMMENT ON COLUMN {SCHEMA}.prod_table.real_cost IS 'Realized (actual) cost of the order. Cost variance = real_cost - est_cost; actual unit cost = real_cost / qty_good.';
COMMENT ON TABLE {SCHEMA}.prod_route IS 'Operations planned for each production order (work center, setup and planned run hours, dates).';
COMMENT ON TABLE {SCHEMA}.prod_journal_route IS 'Route card journal (shop-floor feedback): actual hours vs planned hours (hours_planned), good and scrapped quantity per operation, scrap error_cause, and the casting lot (invent_batch_id) machined. Scrap % = SUM(qty_error) / SUM(qty_good + qty_error) * 100; performance % = SUM(hours_planned) / SUM(hours) * 100.';
COMMENT ON TABLE {SCHEMA}.prod_journal_prod IS 'Report-as-finished journal: finished good and scrapped quantity per production order.';
COMMENT ON TABLE {SCHEMA}.vend_purch_lot IS 'Vendor lots (batch numbers) received for castings, linking receipts, quality orders and machining scrap back to the foundry.';
COMMENT ON TABLE {SCHEMA}.wrk_ctr_downtime IS 'Shop-floor stop registrations per work center: hours lost and reason. OEE availability = (available hours - downtime hours) / available hours.';
COMMENT ON TABLE {SCHEMA}.purch_table IS 'Purchase order headers.';
COMMENT ON TABLE {SCHEMA}.purch_line IS 'Purchase order lines: ordered/received qty, price, confirmed delivery date and actual received date (vendor on-time delivery = received_date <= confirmed_delivery_date). Casting lines reference the production order (prod_id) they were bought for. line_status Open order = not received.';
COMMENT ON TABLE {SCHEMA}.invent_quality_order_table IS 'Quality orders: receipt inspection of vendor lots and final test of production orders, with sampled/failed qty, Pass/Fail result and defect type.';
COMMENT ON TABLE {SCHEMA}.invent_sum IS 'Current on-hand inventory per item (physical_inventory), reserved qty, qty on open purchase orders (on_order) and safety stock.';
"""

# Curated KPI view: OEE needs capacity, downtime and shop-floor feedback
# together; one model keeps the AI's SQL to a single SELECT.
KPI_VIEWS = f"""
CREATE VIEW {SCHEMA}.v_work_center_oee_weekly AS
WITH j AS (SELECT wrk_ctr_id, DATE_TRUNC('week', trans_date)::date AS week_start, SUM(hours) AS actual_hours,
                  SUM(hours_planned) AS planned_hours, SUM(qty_good) AS good_qty, SUM(qty_error) AS scrap_qty
           FROM {SCHEMA}.prod_journal_route GROUP BY 1, 2),
     d AS (SELECT wrk_ctr_id, DATE_TRUNC('week', start_date)::date AS week_start, SUM(hours) AS downtime_hours
           FROM {SCHEMA}.wrk_ctr_downtime GROUP BY 1, 2)
SELECT c.wrk_ctr_id, w.name AS work_center_name, c.week_start, c.available_hours,
       COALESCE(d.downtime_hours, 0) AS downtime_hours, COALESCE(j.planned_hours, 0) AS planned_hours,
       COALESCE(j.actual_hours, 0) AS actual_hours, COALESCE(j.good_qty, 0) AS good_qty,
       COALESCE(j.scrap_qty, 0) AS scrap_qty,
       ROUND(100 * COALESCE(j.actual_hours, 0) / NULLIF(c.available_hours, 0), 1) AS utilization_pct,
       ROUND(100 * (1 - COALESCE(d.downtime_hours, 0) / NULLIF(c.available_hours, 0)), 1) AS availability_pct,
       ROUND(100 * j.planned_hours / NULLIF(j.actual_hours, 0), 1) AS performance_pct,
       ROUND(100.0 * j.good_qty / NULLIF(j.good_qty + j.scrap_qty, 0), 1) AS quality_pct,
       ROUND(100 * (1 - COALESCE(d.downtime_hours, 0) / NULLIF(c.available_hours, 0))
             * (j.planned_hours / NULLIF(j.actual_hours, 0))
             * (j.good_qty::numeric / NULLIF(j.good_qty + j.scrap_qty, 0)), 1) AS oee_pct
FROM {SCHEMA}.wrk_ctr_capacity c
JOIN {SCHEMA}.wrk_ctr_table w ON w.wrk_ctr_id = c.wrk_ctr_id
LEFT JOIN j ON j.wrk_ctr_id = c.wrk_ctr_id AND j.week_start = c.week_start
LEFT JOIN d ON d.wrk_ctr_id = c.wrk_ctr_id AND d.week_start = c.week_start
WHERE c.week_start <= CURRENT_DATE;
COMMENT ON VIEW {SCHEMA}.v_work_center_oee_weekly IS 'KPI view: weekly utilization, OEE and its components per work center. For a period, OEE = availability x performance x quality computed from the SUM of the hour and quantity columns (not the average of weekly percentages).';
"""

TABLE_ORDER = [
    "invent_item_group", "vend_table", "cust_table", "wrk_ctr_table", "invent_table", "bom_table", "bom",
    "route_table", "route", "wrk_ctr_capacity", "material_price_index", "sales_table", "sales_line",
    "prod_table", "prod_route", "vend_purch_lot", "purch_table", "purch_line", "prod_journal_route",
    "prod_journal_prod", "wrk_ctr_downtime", "invent_quality_order_table", "invent_sum",
]


def code(text: str) -> str:
    return (text.replace('"', "").replace("-1/2", ".5").replace("/", "-").replace(" ", "")
            .replace("GPM", "G").replace("HP", "H").replace("psi", "P").upper())


def size_bucket(rank: float) -> str:
    return "S" if rank < 0.3 else "M" if rank < 0.6 else "L" if rank < 0.85 else "XL"


class Generator:
    def __init__(self, as_of: dt.date):
        self.rng = np.random.default_rng(SEED)
        self.as_of = as_of
        self.cur_week = monday(as_of)
        self.weeks = [self.cur_week - dt.timedelta(weeks=HISTORY_WEEKS - i) for i in range(HISTORY_WEEKS)]
        self.fut = [self.cur_week + dt.timedelta(weeks=i) for i in range(FUTURE_WEEKS)]
        self.all_weeks = self.weeks + self.fut
        self.T = HISTORY_WEEKS
        self.t = {}

    def recent(self, d: dt.date, weeks: int) -> bool:
        return d >= self.cur_week - dt.timedelta(weeks=weeks)

    # ── masters ──────────────────────────────────────────────────────────
    def build_masters(self):
        rng = self.rng
        self.t["invent_item_group"] = pd.DataFrame(
            [(g, g) for g in ["Pumps", "Valves", "Packages", "Subassemblies", "Castings", "Bar & Plate", "Seals",
                              "Bearings", "Motors", "Fasteners", "Coatings", "Packaging"]],
            columns=["item_group_id", "name"])
        self.t["vend_table"] = pd.DataFrame(
            [(a, n, c, g, lt, rng.choice(["Net 30", "Net 45", "Net 60"])) for a, n, c, g, lt, _ot, _f in VENDORS],
            columns=["vend_account", "name", "city_state", "vend_group", "lead_time_days", "payment_terms"])
        self.vend = {v[0]: dict(name=v[1], group=v[3], lead=v[4], on_time=v[5], flag=v[6]) for v in VENDORS}
        self.t["cust_table"] = pd.DataFrame(
            [(f"C{2001 + i}", n, g, s, float(sz * 60000), rng.choice(["Net 30", "Net 45"]))
             for i, (n, g, s, sz) in enumerate(CUSTOMERS)],
            columns=["cust_account", "name", "cust_group", "state", "credit_max", "payment_terms"])
        self.cust_ids = [f"C{2001 + i}" for i in range(len(CUSTOMERS))]
        self.cust_group = [c[1] for c in CUSTOMERS]
        self.cust_size = np.array([c[3] for c in CUSTOMERS], dtype=float)
        self.apex = self.cust_ids[[c[0] for c in CUSTOMERS].index(OEM_SURGE_CUSTOMER)]
        self.t["wrk_ctr_table"] = pd.DataFrame(WORK_CENTERS, columns=[
            "wrk_ctr_id", "name", "wrk_ctr_group", "hourly_rate", "capacity_hours_per_week"])
        self.wc_rate = {w[0]: w[3] for w in WORK_CENTERS}
        self.wc_cap = {w[0]: w[4] for w in WORK_CENTERS}

        # monthly price index; index 100 = 12 months before as_of
        months = pd.date_range(self.weeks[0].replace(day=1) - pd.DateOffset(months=6),
                               self.as_of.replace(day=1), freq="MS").date
        base_month = (self.as_of.replace(day=1) - pd.DateOffset(months=12)).date()
        rows, self.price_idx = [], {}
        for mcode, name, price, shape in PRICE_INDEX:
            n = len(months)
            k = np.arange(n) - (n - 1)  # 0 = current month
            if shape == "surge":
                path = 100 + np.where(k > -6, 18 * (k + 6) / 6, 0) + rng.normal(0, 0.6, n)
            elif shape == "mild_up":
                path = 100 + 0.35 * (k + 12) + rng.normal(0, 0.8, n)
            else:
                path = 100 + rng.normal(0, 1.0, n)
            ref = path[list(months).index(base_month)]
            path = path / ref * 100
            for m, v in zip(months, path):
                rows.append((mcode, name, m, round(price * v / 100, 3), round(float(v), 1)))
                self.price_idx[(mcode, m)] = float(v)
        self.t["material_price_index"] = pd.DataFrame(rows, columns=[
            "material_code", "material_name", "price_month", "price_per_lb", "index_value"])

    def idx(self, material: str, d: dt.date) -> float:
        return self.price_idx.get((MATERIAL_INDEX.get(material, material), d.replace(day=1)), 100.0)

    # ── items, BOMs, routes ──────────────────────────────────────────────
    def build_items(self):
        rng = self.rng
        items, boms, bom_lines, routes, route_lines = {}, [], [], [], []
        self.fg = []  # finished goods (manufactured)

        def add_item(item_id, name, typ, group, cost, **kw):
            if item_id not in items:
                items[item_id] = dict(item_id=item_id, item_name=name, item_type=typ, item_group_id=group,
                                      product_family=kw.get("family"), material=kw.get("material"),
                                      size_text=kw.get("size"), variant=kw.get("variant"), unit_id="ea",
                                      std_cost=round(cost, 2), sales_price=kw.get("price"),
                                      primary_vend_account=kw.get("vendor"), weight_lb=kw.get("weight"))
            return item_id

        line_id = [0]

        def add_bom(parent, name, comps):
            bom_id = f"B-{parent}"
            boms.append((bom_id, parent, name, True))
            for n, (comp, qty, typ) in enumerate(comps, 1):
                line_id[0] += 1
                bom_lines.append((line_id[0], bom_id, n * 10, comp, qty, typ, 0.0 if typ == "Phantom" else 1.0))
            return bom_id

        mat_factor = {"CI": 0.9, "DI": 1.05, "CS": 1.0, "SS": 1.55}
        mat_share = {"CI": 1.3, "DI": 0.8, "CS": 1.2, "SS": 0.55}
        pump_fg = {}
        for fam, fname, group, tmpl, sizes, mats, variants, (plo, phi), base_dem, cnc in FAMILIES:
            for si, size in enumerate(sizes):
                rank = si / max(1, len(sizes) - 1)
                bucket = size_bucket(rank)
                for mat in mats:
                    for vi, var in enumerate(variants):
                        vfac = 1 + 0.18 * vi if var else 1.0
                        price = (plo + (phi - plo) * rank ** 1.4) * mat_factor[mat] * vfac * rng.uniform(0.95, 1.05)
                        price = round(price, -1 if price > 1000 else 0)
                        std = price / rng.uniform(1.55, 1.85)
                        item_id = "-".join(x for x in [fam, code(size), mat, code(var) if var else None] if x)
                        name = f"{fname} {size} {MATERIALS[mat]}" + (f" {var}" if var else "")
                        weight = round((8 + 160 * rank ** 1.6) * (6 if fam in ("SPL", "PKG") else 1) * vfac, 1)
                        add_item(item_id, name, "BOM", group, std, family=fname, material=MATERIALS[mat],
                                 size=size, variant=var, price=price, weight=weight)
                        demand = base_dem * (1.6 - rank) * mat_share[mat] / (1 + 0.25 * vi)
                        fg = dict(item_id=item_id, family=fam, tmpl=tmpl, mat=mat, rank=rank, bucket=bucket,
                                  std=std, price=price, demand=demand, cnc=cnc, size=size, castings=[])
                        # phantom subassemblies and purchased components
                        cv_pref, _cv_alt = CASTING_VENDOR[mat]
                        cast_w = max(2.0, weight * 0.55)
                        cast_cost = cast_w * 0.62 * {"CI": 1.0, "DI": 1.15, "CS": 1.3, "SS": 4.8}[mat] * 2.2
                        key = f"{fam}-{code(size)}-{mat}"
                        comps = []
                        if tmpl == "pump":
                            casing = add_item(f"CST-CSG-{key}", f"Casing casting {fname} {size} {MATERIALS[mat]}",
                                              "Item", "Castings", cast_cost * 0.6, vendor=cv_pref, material=MATERIALS[mat],
                                              weight=round(cast_w * 0.6, 1))
                            impeller = add_item(f"CST-IMP-{key}", f"Impeller casting {fname} {size} {MATERIALS[mat]}",
                                                "Item", "Castings", cast_cost * 0.25, vendor=cv_pref, material=MATERIALS[mat],
                                                weight=round(cast_w * 0.25, 1))
                            bar = add_item(f"BAR-SHAFT-{bucket}", f"Shaft bar stock 416 SS ({bucket})", "Item",
                                           "Bar & Plate", {"S": 18, "M": 34, "L": 61, "XL": 105}[bucket], vendor="V1004")
                            seal = add_item(f"SEAL-MECH-{bucket}", f"Mechanical seal ({bucket})", "Item", "Seals",
                                            {"S": 42, "M": 78, "L": 145, "XL": 260}[bucket], vendor="V1006")
                            brg = add_item(f"BRG-SET-{bucket}", f"Bearing set ({bucket})", "Item", "Bearings",
                                           {"S": 25, "M": 48, "L": 96, "XL": 180}[bucket], vendor="V1007")
                            stages = int(var.split("-")[0]) if var and "stage" in var else 1
                            ph1 = add_item(f"PH-CSG-{key}", f"Machined casing {fname} {size} {MATERIALS[mat]}",
                                           "Phantom", "Subassemblies", cast_cost * 0.75)
                            ph2 = add_item(f"PH-ROT-{key}" + (f"-{stages}" if stages > 1 else ""),
                                           f"Rotating assembly {fname} {size} {MATERIALS[mat]}"
                                           + (f" {stages}-stage" if stages > 1 else ""), "Phantom", "Subassemblies",
                                           cast_cost * 0.3 * stages + 80)
                            if not any(b[1] == ph1 for b in boms):
                                add_bom(ph1, items[ph1]["item_name"], [(casing, 1, "Item"),
                                                                     (f"FST-KIT-{bucket}", 1, "Item")])
                            if not any(b[1] == ph2 for b in boms):
                                add_bom(ph2, items[ph2]["item_name"], [(impeller, stages, "Item"), (bar, 1, "Item"),
                                                                     (seal, 1, "Item"), (brg, 1, "Item")])
                            fg["castings"] = [(casing, 1), (impeller, stages)]
                            comps = [(ph1, 1, "Phantom"), (ph2, 1, "Phantom")]
                            pump_fg[(fam, size, mat)] = item_id
                        elif tmpl == "valve":
                            body = add_item(f"CST-BDY-{key}", f"Body casting {fname} {size} {MATERIALS[mat]}", "Item",
                                            "Castings", cast_cost * 0.7, vendor=cv_pref, material=MATERIALS[mat],
                                            weight=round(cast_w * 0.7, 1))
                            trim_mat = "SS" if mat == "SS" else "CS"
                            trim = add_item(f"BAR-TRIM-{trim_mat}-{bucket}", f"Trim/stem bar stock {MATERIALS[trim_mat]} ({bucket})",
                                            "Item", "Bar & Plate", {"S": 9, "M": 21, "L": 44, "XL": 82}[bucket]
                                            * (2.6 if trim_mat == "SS" else 1), vendor="V1004",
                                            material=MATERIALS[trim_mat])
                            seat = add_item(f"SEAL-SEAT-{bucket}", f"Seat and seal kit ({bucket})", "Item", "Seals",
                                            {"S": 12, "M": 26, "L": 55, "XL": 98}[bucket], vendor="V1006")
                            ph1 = add_item(f"PH-BDY-{key}", f"Machined body {fname} {size} {MATERIALS[mat]}", "Phantom",
                                           "Subassemblies", cast_cost * 0.85)
                            ph2 = add_item(f"PH-TRM-{fam}-{code(size)}-{trim_mat}", f"Trim kit {fname} {size} {MATERIALS[trim_mat]}",
                                           "Phantom", "Subassemblies", 40 + 60 * rank)
                            if not any(b[1] == ph1 for b in boms):
                                add_bom(ph1, items[ph1]["item_name"], [(body, 1, "Item"), (f"FST-KIT-{bucket}", 1, "Item")])
                            if not any(b[1] == ph2 for b in boms):
                                add_bom(ph2, items[ph2]["item_name"], [(trim, 1, "Item"), (seat, 1, "Item")])
                            fg["castings"] = [(body, 1)]
                            comps = [(ph1, 1, "Phantom"), (ph2, 1, "Phantom")]
                        else:  # package: pump FG + motor + baseplate
                            pfam, psize = PACKAGE_PUMP[size]
                            pump_id = pump_fg.get((pfam, psize, mat)) or pump_fg.get((pfam, psize, "DI"))
                            hp = var.split()[0]
                            motor = add_item(f"MTR-{hp}HP", f"TEFC motor {hp} HP 1800 rpm", "Item", "Motors",
                                             {"10": 1350, "25": 2900, "50": 5400}[hp],
                                             vendor="V1005" if hp != "50" else "V1011")
                            plate = add_item(f"PLT-BASE-{bucket}", f"Baseplate steel plate ({bucket})", "Item",
                                             "Bar & Plate", {"S": 140, "M": 210, "L": 320, "XL": 480}[bucket], vendor="V1004")
                            coupling = add_item(f"CPL-{hp}HP", f"Flexible coupling kit {hp} HP", "Item", "Bar & Plate",
                                                {"10": 95, "25": 160, "50": 290}[hp], vendor="V1004")
                            comps = [(pump_id, 1, "Item"), (motor, 1, "Item"), (plate, 1, "Item"), (coupling, 1, "Item")]
                            fg["pump"] = pump_id
                        for b in ("S", "M", "L", "XL"):
                            add_item(f"FST-KIT-{b}", f"Fastener kit ({b})", "Item", "Fasteners",
                                     {"S": 6, "M": 11, "L": 19, "XL": 34}[b], vendor="V1008")
                            add_item(f"CRT-{b}", f"Shipping crate ({b})", "Item", "Packaging",
                                     {"S": 18, "M": 32, "L": 58, "XL": 110}[b], vendor="V1010")
                        add_item("PNT-EPOXY", "Epoxy powder coat (lb)", "Item", "Coatings", 6.5, vendor="V1009")
                        if mat != "SS":
                            comps.append(("PNT-EPOXY", round(0.4 + 6 * rank ** 1.3 * (4 if tmpl == "package" else 1), 2), "Item"))
                        comps.append((f"CRT-{bucket}", 1, "Item"))
                        fg["bom_id"] = add_bom(item_id, name, comps)
                        # route
                        route_id = f"R-{item_id}"
                        routes.append((route_id, item_id, f"Route {name}"))
                        ops = []
                        for opr, wc, setup, (rlo, rhi), applies_ss in ROUTES[tmpl]:
                            if mat == "SS" and not applies_ss:
                                continue
                            wc = cnc if wc == "{cnc}" else wc
                            run = float(rlo + (rhi - rlo) * rank * rng.uniform(0.85, 1.15))
                            ops.append([opr, wc, setup, run])
                        fg["route_id"], fg["ops"] = route_id, ops
                        self.fg.append(fg)
        self.items = items
        self.boms, self.bom_lines, self.routes_hdr = boms, bom_lines, routes
        self.fg_by_id = {f["item_id"]: f for f in self.fg}
        self.paint_items = {f["item_id"] for f in self.fg if any(o[1] == "PNT-01" for o in f["ops"])}

    # ── demand and sales ─────────────────────────────────────────────────
    def build_sales(self):
        rng = self.rng
        n_w = len(self.all_weeks)
        woy = np.array([w.isocalendar()[1] for w in self.all_weeks], dtype=float)
        trend = 1 + 0.04 * (np.arange(n_w) - self.T) / 52
        affinity = {  # customer-group weights per finished-good group
            "pump": {"OEM": 3.0, "Distributor": 1.6, "EPC Contractor": 1.2, "Municipal": 1.4, "Oil & Gas": 1.0,
                     "Food & Beverage": 0.8, "Process Industry": 1.0, "Power Generation": 0.8},
            "valve": {"OEM": 0.6, "Distributor": 3.0, "EPC Contractor": 1.4, "Municipal": 1.2, "Oil & Gas": 1.6,
                      "Food & Beverage": 1.0, "Process Industry": 1.4, "Power Generation": 1.0},
            "package": {"OEM": 2.2, "Distributor": 0.6, "EPC Contractor": 2.4, "Municipal": 1.8, "Oil & Gas": 0.8,
                        "Food & Beverage": 0.5, "Process Industry": 1.0, "Power Generation": 1.4},
        }
        self.sales_qty = {}  # item -> weekly qty array (all weeks)
        lines, headers = [], {}
        line_id = 0
        for f in self.fg:
            season = 1 + (0.22 * np.exp(-((woy - 22) / 8) ** 2) if f["tmpl"] != "valve" else 0.06 * np.cos(2 * np.pi * (woy - 20) / 52))
            mu = f["demand"] * season * trend * rng.uniform(0.8, 1.2)
            w = np.array([affinity[f["tmpl"]][g] for g in self.cust_group]) * self.cust_size
            w = w / w.sum()
            qty_w = np.zeros(n_w, dtype=int)
            for t in range(n_w):
                n_lines = rng.poisson(max(0.15, mu[t] / 2.2))
                for _ in range(n_lines):
                    c = int(rng.choice(len(self.cust_ids), p=w))
                    q = int(max(1, nb_sample(rng, np.array([2.2]), k=3)[0]))
                    lines.append([c, t, f["item_id"], q])
                    qty_w[t] += q
            # planted OEM surge: Apex orders extra pumps and packages recently
            if f["family"] in ("ESP", "PKG", "SPL"):
                for t in range(self.T - STORY_SURGE_WEEKS, n_w):
                    for _ in range(rng.poisson(mu[t] * 0.75 / 2.0)):
                        q = int(max(1, rng.poisson(2.5)))
                        lines.append([self.cust_ids.index(self.apex), t, f["item_id"], q])
                        qty_w[t] += q
            self.sales_qty[f["item_id"]] = qty_w
        # package demand drives dependent demand for their pumps
        for f in self.fg:
            if f["tmpl"] == "package" and f.get("pump") in self.sales_qty:
                self.sales_qty[f["pump"]] = self.sales_qty[f["pump"]] + self.sales_qty[f["item_id"]]
        self.raw_sales_lines = lines

    def finalize_sales(self, finish_by_item_week):
        """Turn raw sales lines into AX sales orders once production dates are known."""
        rng = self.rng
        hdr, rows = {}, []
        line_counter = defaultdict(int)
        for k, (c, t, item, q) in enumerate(self.raw_sales_lines):
            week = self.all_weeks[t]
            key = (c, t)
            if key not in hdr:
                hdr[key] = f"SO-{500000 + len(hdr) + 1}"
            sid = hdr[key]
            order_date = week - dt.timedelta(days=int(rng.integers(10, 25)))
            confirmed = week + dt.timedelta(days=int(rng.integers(1, 5)))
            f = self.fg_by_id[item]
            price = round(f["price"] * (1 - rng.uniform(0, 0.12) if self.cust_group[c] in ("Distributor", "OEM") else 1), 2)
            fin = finish_by_item_week.get((item, t))
            shipped = None
            status = "Open order"
            if fin is not None:
                ship = max(confirmed - dt.timedelta(days=int(rng.integers(0, 3))), fin + dt.timedelta(days=1))
                if ship <= self.as_of:
                    shipped, status = ship, "Invoiced"
            elif t < self.T:  # covered from stock
                ship = confirmed + dt.timedelta(days=int(rng.integers(-2, 2)))
                if ship <= self.as_of:
                    shipped, status = ship, "Invoiced"
            line_counter[sid] += 1
            rows.append((k + 1, sid, line_counter[sid] * 10, item, q, price, round(price * q, 2), confirmed, shipped,
                         status))
        self.t["sales_line"] = pd.DataFrame(rows, columns=[
            "sales_line_id", "sales_id", "line_num", "item_id", "qty_ordered", "sales_price", "line_amount",
            "confirmed_ship_date", "shipped_date", "line_status"])
        open_ids = set(self.t["sales_line"].loc[self.t["sales_line"].line_status == "Open order", "sales_id"])
        hrows = []
        for (c, t), sid in hdr.items():
            week = self.all_weeks[t]
            hrows.append((sid, self.cust_ids[c], week - dt.timedelta(days=int(rng.integers(10, 25))),
                          week + dt.timedelta(days=2), "Open order" if sid in open_ids else "Invoiced"))
        self.t["sales_table"] = pd.DataFrame(hrows, columns=[
            "sales_id", "cust_account", "order_date", "requested_ship_date", "sales_status"])

    # ── production + casting purchases ───────────────────────────────────
    def build_production(self):
        rng = self.rng
        orders = []
        for f in self.fg:
            q_w = self.sales_qty[f["item_id"]]
            avg = q_w[: self.T].mean()
            cycle = 1 if avg > 8 else 2 if avg > 3 else 3 if avg > 1 else 4
            t = int(rng.integers(0, cycle))
            while t < len(self.all_weeks):
                qty = int(q_w[t: t + cycle].sum())
                if qty > 0:
                    qty = int(np.ceil(qty * rng.uniform(1.0, 1.08)))
                    orders.append(dict(item=f["item_id"], t=t, cycle=cycle, qty=qty))
                t += cycle
        self.orders = orders

        # calibrate run hours so each work center's historical load is realistic
        target = {wc: 0.68 for wc in self.wc_cap}
        target.update({"CNC-04": 0.80, "PNT-01": 0.70, "ASM-01": 0.74, "TST-01": 0.72, "WLD-01": 0.62})
        load = defaultdict(float)
        for o in orders:
            if o["t"] >= self.T - STORY_PAINT_WEEKS - 52 and o["t"] < self.T - STORY_PAINT_WEEKS:
                for opr, wc, setup, run in self.fg_by_id[o["item"]]["ops"]:
                    load[wc] += setup + run * o["qty"]
        weeks_in = 52
        self.scale = {wc: (target[wc] * self.wc_cap[wc] * weeks_in) / load[wc] if load[wc] else 1.0
                      for wc in self.wc_cap}
        for f in self.fg:
            for op in f["ops"]:
                op[3] = op[3] * self.scale[op[1]]
                op[2] = op[2] * min(1.0, self.scale[op[1]])

    def simulate(self):
        rng = self.rng
        as_of = self.as_of
        prod_rows, route_rows, jr_rows, jp_rows = [], [], [], []
        purch_lines, lots, qual = [], [], []
        finish_by_item_week = {}
        pr_id = jr_id = jp_id = pl_id = 0
        lot_seq = defaultdict(int)
        paint_cap_recent = None
        for n, o in enumerate(self.orders):
            f = self.fg_by_id[o["item"]]
            week = self.all_weeks[o["t"]]
            prod_id = f"P{300000 + n + 1}"
            ops = f["ops"]
            op_days = [max(1, int(np.ceil((s + r * o["qty"]) / 14))) + 1 for _opr, _wc, s, r in ops]
            # produce ahead of the demand week so goods are ready ~2 days before it
            sched_end = week - dt.timedelta(days=int(rng.integers(1, 4)))
            sched_start = sched_end - dt.timedelta(days=int(sum(op_days)))

            # castings bought for this order (preferred foundry ~85%)
            mat_delay = 0
            batch_for_cnc = None
            for comp, per in f.get("castings", []):
                cv_pref, cv_alt = CASTING_VENDOR[f["mat"]]
                vend = cv_pref if rng.random() < 0.85 else cv_alt
                v = self.vend[vend]
                need = int(np.ceil(o["qty"] * per * 1.03))
                due = sched_start - dt.timedelta(days=2)
                order_date = due - dt.timedelta(days=v["lead"])
                p_on_time = v["on_time"]
                if v["flag"] == "deteriorating" and self.recent(due, STORY_VENDOR_WEEKS):
                    p_on_time = 0.55
                late = rng.random() > p_on_time
                delay = int(rng.integers(6, 22)) if late else int(rng.integers(-3, 1))
                received = due + dt.timedelta(days=delay)
                pl_id += 1
                price = round(self.items[comp]["std_cost"] * self.idx(f["mat"], order_date) / 100, 2)
                lot = None
                if received <= as_of:
                    yw = received.strftime("%y%W")
                    lot_seq[(vend, yw)] += 1
                    lot = f"{vend[1:]}-{yw}-{lot_seq[(vend, yw)]:03d}"
                    lots.append((lot, vend, comp, received))
                    status, qty_rec = "Received", need
                else:
                    status, qty_rec, received_out = "Open order", 0, None
                purch_lines.append([pl_id, vend, order_date, comp, prod_id, need, qty_rec, price, round(price * need, 2),
                                    due, received if received <= as_of else None, lot, status])
                mat_delay = max(mat_delay, (received - sched_start).days)
                if lot and comp.startswith(("CST-CSG", "CST-BDY")):
                    batch_for_cnc = (lot, vend)
                # receipt inspection of foundry lots
                if lot and rng.random() < 0.4:
                    porous = vend == "V1001" and self.recent(received, STORY_SCRAP_WEEKS + 2)
                    fail_p = 0.16 if porous else 0.02
                    sampled = min(need, 5)
                    failed = int(rng.binomial(sampled, fail_p))
                    qual.append(("Purchase", comp, vend, pl_id, None, lot, "Receipt inspection",
                                 received + dt.timedelta(days=1), sampled, failed, "Fail" if failed else "Pass",
                                 ("Porosity" if porous else rng.choice(["Dimensional", "Porosity", "Surface finish"]))
                                 if failed else None))

            # delays: late castings, paint backlog, noise
            delay_reasons = []
            delay = 0
            if mat_delay > 0:
                delay += mat_delay
                delay_reasons.append(("Waiting for castings", mat_delay))
            if o["item"] in self.paint_items:
                if self.recent(week, STORY_PAINT_WEEKS):
                    d = int(rng.integers(2, 9)) if rng.random() < 0.7 else 0
                else:
                    d = int(rng.integers(1, 3)) if rng.random() < 0.08 else 0
                if d:
                    delay += d
                    delay_reasons.append(("Paint line backlog", d))
            if rng.random() < 0.07:
                d = int(rng.integers(1, 4))
                delay += d
                delay_reasons.append((str(rng.choice(["Machine breakdown", "Operator shortage", "Engineering change"])), d))
            reason = max(delay_reasons, key=lambda x: x[1])[0] if delay_reasons else None
            finished = sched_end + dt.timedelta(days=delay)

            if finished <= as_of:
                status = "Ended" if finished < as_of - dt.timedelta(days=14) else "Reported as finished"
            elif sched_start <= as_of:
                status = "Started"
            elif sched_start <= as_of + dt.timedelta(days=14):
                status = "Released"
            else:
                status = "Scheduled"
            complete = status in ("Ended", "Reported as finished")
            real_start = sched_start + dt.timedelta(days=max(0, min(mat_delay, 20))) if status != "Scheduled" and status != "Released" else None

            # operations: planned + shop-floor feedback
            qty_in = o["qty"]
            total_err = 0
            hours_ratio = []
            day_cursor = real_start or sched_start
            span = max(1, (finished - (real_start or sched_start)).days)
            for k, (opr, wc, setup, run) in enumerate(ops):
                planned = setup + run * o["qty"]
                pr_id += 1
                op_from = sched_start + dt.timedelta(days=int(sum(op_days[:k])))
                route_rows.append((pr_id, prod_id, opr, wc, round(setup, 2), round(run * o["qty"], 2), op_from,
                                   op_from + dt.timedelta(days=op_days[k])))
                op_date = (real_start or sched_start) + dt.timedelta(days=int(span * (k + 1) / len(ops)))
                done = complete or (status == "Started" and op_date <= as_of)
                if not done:
                    continue
                err, cause, batch = 0, None, None
                if wc.startswith("CNC"):
                    rate = 0.018
                    batch = batch_for_cnc[0] if batch_for_cnc else None
                    if (wc == "CNC-04" and batch_for_cnc and batch_for_cnc[1] == "V1001"
                            and self.recent(op_date, STORY_SCRAP_WEEKS)):
                        rate = 0.095
                        cause = "Material - casting porosity"
                    err = int(rng.binomial(qty_in, rate))
                    if err and cause is None:
                        cause = str(rng.choice(["Machine - tool wear", "Operator - setup error", "Material - casting porosity",
                                                "Material - hard spots"], p=[0.4, 0.3, 0.2, 0.1]))
                elif wc in ("ASM-01", "ASM-02", "TST-01"):
                    err = int(rng.binomial(qty_in, 0.004))
                    cause = "Test failure - leak" if err else None
                eff = rng.lognormal(np.log(1.05), 0.08)
                if wc == "CNC-04" and self.recent(op_date, STORY_SCRAP_WEEKS):
                    eff *= 1.10  # re-machining porous castings
                hours = round(planned * eff, 2)
                hours_ratio.append((hours, planned, wc))
                jr_id += 1
                jr_rows.append((jr_id, prod_id, opr, wc, min(op_date, as_of), hours, round(planned, 2), qty_in - err,
                                err, cause, batch))
                total_err += err
                qty_in -= err

            qty_good = qty_in if complete else 0
            est_cost = round(o["qty"] * f["std"], 2)
            real_cost = None
            if complete:
                jp_id += 1
                jp_rows.append((jp_id, prod_id, finished, qty_good, total_err))
                mat_ratio = self.idx(f["mat"], sched_start) / 100
                act = sum(h for h, _p, _w in hours_ratio)
                plan = sum(p for _h, p, _w in hours_ratio) or 1
                real_cost = round(o["qty"] * f["std"] * (MATERIAL_SHARE * mat_ratio + LABOR_SHARE * act / plan
                                                         + OVERHEAD_SHARE) + total_err * f["std"] * 0.5, 2)
                for tt in range(o["t"], min(o["t"] + o["cycle"], len(self.all_weeks))):
                    finish_by_item_week[(o["item"], tt)] = finished
                # final test quality order on a sample of finished orders
                if rng.random() < 0.25:
                    failed = int(rng.binomial(min(qty_good, 3), 0.01))
                    qual.append(("Production", o["item"], None, None, prod_id, None, "Final test",
                                 finished, min(qty_good, 3), failed, "Fail" if failed else "Pass",
                                 "Leak at seal" if failed else None))
            prod_rows.append((prod_id, o["item"], f["bom_id"], f["route_id"], o["qty"],
                              qty_good if complete else 0, total_err if complete else 0, sched_start, sched_end,
                              real_start, finished if complete else None, status, est_cost, real_cost,
                              max(0, (finished - sched_end).days) if complete else None, reason if complete or status == "Started" else None))

        self.t["prod_table"] = pd.DataFrame(prod_rows, columns=[
            "prod_id", "item_id", "bom_id", "route_id", "qty_sched", "qty_good", "qty_error", "sched_start",
            "sched_end", "real_start", "finished_date", "prod_status", "est_cost", "real_cost", "delay_days",
            "delay_reason"])
        self.t["prod_table"]["delay_days"] = self.t["prod_table"]["delay_days"].astype("Int64")
        self.t["prod_route"] = pd.DataFrame(route_rows, columns=[
            "prod_route_id", "prod_id", "opr_num", "wrk_ctr_id", "setup_hours", "run_hours_planned", "from_date",
            "to_date"])
        self.t["prod_journal_route"] = pd.DataFrame(jr_rows, columns=[
            "journal_line_id", "prod_id", "opr_num", "wrk_ctr_id", "trans_date", "hours", "hours_planned", "qty_good",
            "qty_error", "error_cause", "invent_batch_id"])
        self.t["prod_journal_prod"] = pd.DataFrame(jp_rows, columns=[
            "journal_line_id", "prod_id", "trans_date", "qty_good", "qty_error"])
        self.t["vend_purch_lot"] = pd.DataFrame(lots, columns=["invent_batch_id", "vend_account", "item_id", "received_date"])
        self.casting_lines = purch_lines
        self.qual = qual
        self.finish_by_item_week = finish_by_item_week

    # ── other purchases, purchase headers, quality orders ────────────────
    def build_purchasing(self):
        rng = self.rng
        lines = list(self.casting_lines)
        pl_id = max((l[0] for l in lines), default=0)
        # non-casting components: monthly replenishment per vendor item from production use
        use = defaultdict(lambda: defaultdict(float))
        explode_cache = {}

        def explode(item, qty, acc):
            if item in explode_cache:
                for c, q in explode_cache[item].items():
                    acc[c] += q * qty
                return
            local = defaultdict(float)
            for _lid, bom_id, _ln, comp, bq, typ, _s in (l for l in self.bom_lines if l[1] == f"B-{item}"):
                if typ == "Phantom":
                    sub = defaultdict(float)
                    explode(comp, 1, sub)
                    for c, q in sub.items():
                        local[c] += q * bq
                else:
                    local[comp] += bq
            explode_cache[item] = local
            for c, q in local.items():
                acc[c] += q * qty

        for o in self.orders:
            month = self.all_weeks[o["t"]].replace(day=1)
            acc = defaultdict(float)
            explode(o["item"], o["qty"], acc)
            for comp, q in acc.items():
                if not comp.startswith("CST-") and comp not in self.fg_by_id:
                    use[comp][month] += q
        for comp, by_month in use.items():
            vend = self.items[comp]["primary_vend_account"]
            v = self.vend[vend]
            for month, q in by_month.items():
                due = month - dt.timedelta(days=3)
                order_date = due - dt.timedelta(days=v["lead"])
                late = rng.random() > v["on_time"]
                received = due + dt.timedelta(days=int(rng.integers(3, 12)) if late else int(rng.integers(-2, 1)))
                qty = int(np.ceil(q * 1.02))
                mat = "SS" if "SS" in comp else "CS"
                price = round(self.items[comp]["std_cost"] * (self.idx(mat, order_date) / 100 if comp.startswith("BAR") else 1), 2)
                pl_id += 1
                rec = received <= self.as_of
                lines.append([pl_id, vend, order_date, comp, None, qty, qty if rec else 0, price, round(price * qty, 2),
                              due, received if rec else None, None, "Received" if rec else "Open order"])
        # headers: one PO per vendor per order week
        hdr, out = {}, []
        line_no = defaultdict(int)
        for l in sorted(lines, key=lambda x: (x[2], x[0])):
            pl_id, vend, order_date, comp, prod_id, qty, qrec, price, amt, due, rec, lot, status = l
            key = (vend, monday(order_date))
            if key not in hdr:
                hdr[key] = f"PO-{700000 + len(hdr) + 1}"
            pid = hdr[key]
            line_no[pid] += 1
            out.append((pl_id, pid, line_no[pid] * 10, comp, prod_id, qty, qrec, price, amt, due, rec, lot, status))
        pl = pd.DataFrame(out, columns=[
            "purch_line_id", "purch_id", "line_num", "item_id", "prod_id", "qty_ordered", "qty_received", "purch_price",
            "line_amount", "confirmed_delivery_date", "received_date", "invent_batch_id", "line_status"])
        self.t["purch_line"] = pl.sort_values("purch_line_id").reset_index(drop=True)
        open_po = set(pl.loc[pl.line_status == "Open order", "purch_id"])
        self.t["purch_table"] = pd.DataFrame(
            [(pid, vend, wk, "Open order" if pid in open_po else "Received") for (vend, wk), pid in hdr.items()],
            columns=["purch_id", "vend_account", "order_date", "purch_status"])
        self.t["invent_quality_order_table"] = pd.DataFrame(
            [(f"QO-{800000 + i + 1}", *q) for i, q in enumerate(self.qual)],
            columns=["quality_order_id", "reference_type", "item_id", "vend_account", "purch_line_id", "prod_id",
                     "invent_batch_id", "test_group", "test_date", "qty_sampled", "qty_failed", "result", "defect_type"])
        for col in ("purch_line_id",):
            self.t["invent_quality_order_table"][col] = self.t["invent_quality_order_table"][col].astype("Int64")

    # ── capacity, downtime, inventory ────────────────────────────────────
    def build_capacity(self):
        rng = self.rng
        jr = self.t["prod_journal_route"]
        jr_week = jr.assign(week=[monday(d) for d in jr.trans_date]).groupby(["wrk_ctr_id", "week"]).hours.sum()
        paint_recent = [jr_week.get(("PNT-01", w), 0.0) for w in self.weeks[-STORY_PAINT_WEEKS:-1]]
        paint_one_shift = round(max(40.0, np.mean(paint_recent) / 0.92), 1) if paint_recent else 56.0
        rows, down = [], []
        did = 0
        for w in self.all_weeks:
            hol_days = sum(1 for d, _n in us_holidays(w.year).items() if w <= d < w + dt.timedelta(days=5))
            for wc, cap in self.wc_cap.items():
                shifts = 2 if cap >= 80 else 1
                avail = cap * (5 - hol_days) / 5
                if wc == "PNT-01" and self.recent(w, STORY_PAINT_WEEKS):
                    shifts, avail = 1, paint_one_shift * (5 - hol_days) / 5
                rows.append((wc, w, round(avail, 1), shifts))
                if w > self.cur_week:
                    continue
                n_ev = rng.poisson(1.1)
                for _ in range(n_ev):
                    p = np.array([0.22, 0.30, 0.10, 0.10, 0.20, 0.08])
                    if wc == "CNC-04" and self.recent(w, STORY_SCRAP_WEEKS):
                        p = np.array([0.15, 0.15, 0.10, 0.05, 0.10, 0.45])
                    if wc in ("ASM-01",) and self.recent(w, STORY_VENDOR_WEEKS):
                        p = np.array([0.10, 0.15, 0.55, 0.05, 0.10, 0.05])
                    reason = str(rng.choice(DOWNTIME_REASONS, p=p / p.sum()))
                    did += 1
                    down.append((did, wc, w + dt.timedelta(days=int(rng.integers(0, 5))),
                                 round(float(rng.uniform(0.5, 6.0)), 2), reason))
        self.t["wrk_ctr_capacity"] = pd.DataFrame(rows, columns=["wrk_ctr_id", "week_start", "available_hours", "shifts"])
        self.t["wrk_ctr_downtime"] = pd.DataFrame(down, columns=["downtime_id", "wrk_ctr_id", "start_date", "hours", "reason"])

    def build_inventory(self):
        rng = self.rng
        pl = self.t["purch_line"]
        on_order = pl[pl.line_status == "Open order"].groupby("item_id").qty_ordered.sum()
        rows = []
        for item_id, it in self.items.items():
            if it["item_type"] == "Phantom":
                continue
            if item_id in self.fg_by_id:
                avg = self.sales_qty[item_id][: self.T][-13:].mean()
                phys = int(rng.poisson(max(0.3, avg * rng.uniform(0.3, 1.5))))
                ss = int(np.ceil(avg * 0.5))
            else:
                ss = int(rng.integers(2, 40))
                phys = int(rng.integers(0, 4 * ss + 5))
                if item_id.startswith("CST-") and it["primary_vend_account"] == "V1001":
                    phys = int(rng.integers(0, max(1, ss // 2)))  # shortage of Great Lakes castings
            rows.append((item_id, phys, int(min(phys, rng.integers(0, phys + 1))), int(on_order.get(item_id, 0)), ss,
                         self.as_of - dt.timedelta(days=int(rng.integers(3, 60)))))
        self.t["invent_sum"] = pd.DataFrame(rows, columns=[
            "item_id", "physical_inventory", "reserved_physical", "on_order", "safety_stock", "last_count_date"])

    def build(self) -> dict:
        steps = [self.build_masters, self.build_items, self.build_sales, self.build_production, self.simulate]
        for s in steps:
            t0 = time.time()
            s()
            print(f"  {s.__name__:<20} {time.time() - t0:5.1f}s")
        t0 = time.time()
        self.finalize_sales(self.finish_by_item_week)
        self.build_purchasing()
        self.build_capacity()
        self.build_inventory()
        print(f"  {'sales/purch/capacity':<20} {time.time() - t0:5.1f}s")
        it = pd.DataFrame(self.items.values())
        it["sales_price"] = it["sales_price"].astype(float)
        self.t["invent_table"] = it
        self.t["bom_table"] = pd.DataFrame(self.boms, columns=["bom_id", "item_id", "name", "approved"])
        self.t["bom"] = pd.DataFrame(self.bom_lines, columns=[
            "bom_line_id", "bom_id", "line_num", "item_id", "bom_qty", "bom_type", "scrap_pct"])
        self.t["route_table"] = pd.DataFrame(self.routes_hdr, columns=["route_id", "item_id", "name"])
        rl, rid = [], 0
        for f in self.fg:
            for opr, wc, setup, run in f["ops"]:
                rid += 1
                rl.append((rid, f["route_id"], opr, wc, round(setup, 2), round(run, 4)))
        self.t["route"] = pd.DataFrame(rl, columns=["route_line_id", "route_id", "opr_num", "wrk_ctr_id", "setup_hours",
                                                    "run_hours_per_unit"])
        return self.t


# ─────────────────────────────────────────────────────────────────────────────
# Storyline assertions (run against the loaded data)
# ─────────────────────────────────────────────────────────────────────────────
STORY_CHECKS = [
    ("CNC-04 scrap % last 8 weeks vs prior year",
     f"""SELECT ROUND(100.0 * SUM(qty_error) FILTER (WHERE trans_date >= %(d8)s) / NULLIF(SUM(qty_good + qty_error) FILTER (WHERE trans_date >= %(d8)s), 0), 1),
               ROUND(100.0 * SUM(qty_error) FILTER (WHERE trans_date < %(d8)s AND trans_date >= %(d60)s) / NULLIF(SUM(qty_good + qty_error) FILTER (WHERE trans_date < %(d8)s AND trans_date >= %(d60)s), 0), 1)
        FROM {SCHEMA}.prod_journal_route WHERE wrk_ctr_id = 'CNC-04'""",
     lambda r: r[0] >= 5.0 and r[1] <= 3.0),
    ("Great Lakes Castings on-time % last 16 weeks vs prior year",
     f"""SELECT ROUND(100.0 * AVG((received_date <= confirmed_delivery_date)::int) FILTER (WHERE confirmed_delivery_date >= %(d16)s), 1),
               ROUND(100.0 * AVG((received_date <= confirmed_delivery_date)::int) FILTER (WHERE confirmed_delivery_date < %(d16)s AND confirmed_delivery_date >= %(d68)s), 1)
        FROM {SCHEMA}.purch_line l JOIN {SCHEMA}.purch_table h USING (purch_id)
        WHERE h.vend_account = 'V1001' AND l.received_date IS NOT NULL""",
     lambda r: r[0] <= 70 and r[1] >= 85),
    ("PNT-01 utilization % last 12 weeks vs prior year",
     f"""WITH w AS (SELECT c.week_start, c.available_hours, COALESCE(SUM(j.hours), 0) AS hours
                   FROM {SCHEMA}.wrk_ctr_capacity c
                   LEFT JOIN {SCHEMA}.prod_journal_route j ON j.wrk_ctr_id = c.wrk_ctr_id
                        AND j.trans_date >= c.week_start AND j.trans_date < c.week_start + 7
                   WHERE c.wrk_ctr_id = 'PNT-01' AND c.week_start < %(cw)s GROUP BY c.week_start, c.available_hours)
        SELECT ROUND(100 * SUM(hours) FILTER (WHERE week_start >= %(d12)s) / SUM(available_hours) FILTER (WHERE week_start >= %(d12)s), 1),
               ROUND(100 * SUM(hours) FILTER (WHERE week_start < %(d13)s AND week_start >= %(d60)s) / SUM(available_hours) FILTER (WHERE week_start < %(d13)s AND week_start >= %(d60)s), 1)
        FROM w""",
     lambda r: r[0] >= 90 and r[1] <= 80),
    ("Late production orders % last 12 weeks vs prior year",
     f"""SELECT ROUND(100.0 * AVG((finished_date > sched_end)::int) FILTER (WHERE finished_date >= %(d12)s), 1),
               ROUND(100.0 * AVG((finished_date > sched_end)::int) FILTER (WHERE finished_date < %(d12)s AND finished_date >= %(d60)s), 1)
        FROM {SCHEMA}.prod_table WHERE finished_date IS NOT NULL""",
     lambda r: r[0] >= r[1] + 20),
    ("Customer on-time delivery % last 12 weeks vs prior year",
     f"""SELECT ROUND(100.0 * AVG((shipped_date <= confirmed_ship_date)::int) FILTER (WHERE shipped_date >= %(d12)s), 1),
               ROUND(100.0 * AVG((shipped_date <= confirmed_ship_date)::int) FILTER (WHERE shipped_date < %(d12)s AND shipped_date >= %(d60)s), 1)
        FROM {SCHEMA}.sales_line WHERE shipped_date IS NOT NULL""",
     lambda r: r[1] >= 85 and r[0] <= r[1] - 15),
    ("Apex Fluid Systems units ordered: last 8 weeks vs previous 8 weeks",
     f"""SELECT SUM(l.qty_ordered) FILTER (WHERE l.confirmed_ship_date >= %(d8)s AND l.confirmed_ship_date < %(cw)s),
               SUM(l.qty_ordered) FILTER (WHERE l.confirmed_ship_date >= %(d16)s AND l.confirmed_ship_date < %(d8)s)
        FROM {SCHEMA}.sales_line l JOIN {SCHEMA}.sales_table h USING (sales_id) JOIN {SCHEMA}.cust_table c USING (cust_account)
        WHERE c.name = 'Apex Fluid Systems'""",
     lambda r: r[0] >= 1.4 * r[1]),
    ("316 SS price index now vs 6 months ago",
     f"""SELECT MAX(index_value) FILTER (WHERE price_month = %(m0)s), MAX(index_value) FILTER (WHERE price_month = %(m6)s)
        FROM {SCHEMA}.material_price_index WHERE material_code = 'SS316'""",
     lambda r: r[0] >= r[1] * 1.12),
]


def check_stories(cur, as_of: dt.date) -> None:
    cw = monday(as_of)
    params = {f"d{w}": cw - dt.timedelta(weeks=w) for w in (8, 12, 13, 16, 60, 68)}
    params.update(cw=cw, m0=as_of.replace(day=1),
                  m6=(pd.Timestamp(as_of.replace(day=1)) - pd.DateOffset(months=6)).date())
    failed = []
    for label, sql, ok in STORY_CHECKS:
        cur.execute(sql, params)
        row = [float(x) if x is not None else 0.0 for x in cur.fetchone()]
        good = ok(row)
        print(f"  {'ok ' if good else 'XX '} {label}: {row[0]:g} vs {row[1]:g}")
        if not good:
            failed.append(label)
    if failed:
        raise SystemExit(f"Storylines did not land: {failed}")


def generate(as_of: dt.date, reset: bool) -> dict[str, int]:
    print(f"Generating manufacturing data as of {as_of} (seed {SEED}) ...")
    tables = Generator(as_of).build()
    with generator_transaction([SCHEMA], reset) as cur:
        cur.execute(DDL)
        cur.execute(COMMENTS)
        counts = {}
        for name in TABLE_ORDER:
            t0 = time.time()
            counts[name] = load_tables(cur, SCHEMA, tables, [name])[name]
            print(f"  loaded {SCHEMA}.{name:<28} {counts[name]:>8,} rows {time.time() - t0:5.1f}s")
        cur.execute(KPI_VIEWS)
        analyze(cur, [SCHEMA])
        print("Storyline checks:")
        check_stories(cur, as_of)
    print("Committed.")
    return counts


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    p.add_argument("--reset", action="store_true", help=f"drop and recreate the {SCHEMA} schema")
    args = p.parse_args()
    generate(args.as_of, args.reset)
    return 0


if __name__ == "__main__":
    sys.exit(main())
