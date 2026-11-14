"""
Generate a synthetic Sage-style supply-chain dataset for the KDAPT demo.

Writes schema `sage` (ERP-side tables) into the demo database (kdapt_demo),
plus a `kdapt_plan` schema with seeded planning parameters (filled by
run_planning.py / the supply-planner service).

Scenario: Harbor & Hearth Home Goods, a US homewares importer/distributor in
New Jersey selling to US retailers, sourcing from ~22 factories (mostly Asia,
plus Mexican nearshore suppliers), ~1,000 SKUs, ~3 years of weekly sales
history up to --as-of, the current open purchase pipeline (orders placed, in
production, on the water, at port) and the receivables ledger. All money is
USD. Planted storylines for the demo:
  - Christmas lines heading for peak-season shortages (late Yiwu containers)
  - containers on the water delayed by port congestion at Savannah
  - a factory (Ningbo Hengda Plastics) whose on-time rate collapsed recently,
    and which is also critically short of polypropylene
  - polypropylene price spike (+~22% in 3 months), copper steadily rising
  - single-source A items, excess slow movers, discontinued SKUs still on order
  - Sage's static reorder levels that ignore seasonality
  - a major customer (ValueCorner Retail Group) paying later and later:
    60-90+ days overdue and on credit hold

Usage:
    python generate_sc_data.py --reset
    python generate_sc_data.py --reset --skus 1000 --as-of 2026-11-14

Connection: DEMO_DB_* settings (docker/.env). Refuses any database other than
DEMO_DB_NAME; --reset drops ONLY the `sage` and `kdapt_plan` schemas.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_common.db import analyze, generator_transaction, load_tables  # noqa: E402
from demo_common.timeseries import monday, nb_sample, round_up, season_curve  # noqa: E402
from catalog import (  # noqa: E402
    BASE_PRODUCTS, CONGESTED_PORT, CUSTOMERS, EXPORT_COUNTRY, FACTORIES, PLANNING_PARAMETERS,
    PORTS_OF_DISCHARGE, PRODUCT_GROUPS, RAW_MATERIALS, ROAD_BORDER_CROSSING, SLOW_PAYER, VARIANTS,
    VESSELS, WAREHOUSES,
)

SCHEMAS = ["sage", "kdapt_plan"]

SEED = 20261014
HISTORY_START = dt.date(2023, 10, 2)  # a Monday
FUTURE_WEEKS = 26

# ─────────────────────────────────────────────────────────────────────────────
# DDL
# ─────────────────────────────────────────────────────────────────────────────
DDL = """
CREATE SCHEMA sage;
COMMENT ON SCHEMA sage IS 'Synthetic Sage-style ERP data for Harbor & Hearth Home Goods, a fictional US homewares importer (KDAPT demo). Money in USD.';

CREATE TABLE sage.product_group (
    product_group_id     integer PRIMARY KEY,
    code                 varchar(10) NOT NULL UNIQUE,
    name                 varchar(60) NOT NULL,
    seasonality_profile  varchar(20) NOT NULL
);
CREATE TABLE sage.warehouse (
    warehouse_id  integer PRIMARY KEY,
    code          varchar(10) NOT NULL UNIQUE,
    name          varchar(60) NOT NULL,
    city          varchar(40) NOT NULL
);
CREATE TABLE sage.raw_material (
    material_id             integer PRIMARY KEY,
    code                    varchar(10) NOT NULL UNIQUE,
    name                    varchar(60) NOT NULL,
    unit                    varchar(10) NOT NULL,
    base_price_usd_per_kg   numeric(10,3) NOT NULL
);
CREATE TABLE sage.raw_material_price (
    material_id        integer NOT NULL REFERENCES sage.raw_material(material_id),
    price_month        date NOT NULL,
    price_usd_per_kg   numeric(10,3) NOT NULL,
    price_index        numeric(8,2) NOT NULL,
    PRIMARY KEY (material_id, price_month)
);
CREATE TABLE sage.pl_supplier_account (
    supplier_id                 integer PRIMARY KEY,
    supplier_account_number     varchar(10) NOT NULL UNIQUE,
    supplier_name               varchar(80) NOT NULL,
    country                     varchar(40) NOT NULL,
    city                        varchar(40) NOT NULL,
    port_of_loading             varchar(40) NOT NULL,
    production_lead_time_days   integer NOT NULL,
    transit_days                integer NOT NULL,
    monthly_capacity_units      integer NOT NULL,
    currency                    varchar(3) NOT NULL,
    payment_terms_days          integer NOT NULL,
    quality_certification       varchar(30),
    is_active                   boolean NOT NULL
);
CREATE TABLE sage.supplier_material_stock (
    supplier_id        integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
    material_id        integer NOT NULL REFERENCES sage.raw_material(material_id),
    available_kg       numeric(12,1) NOT NULL,
    weekly_usage_kg    numeric(12,1) NOT NULL,
    weeks_of_cover     numeric(6,1) NOT NULL,
    stock_status       varchar(10) NOT NULL,
    as_of_date         date NOT NULL,
    PRIMARY KEY (supplier_id, material_id)
);
CREATE TABLE sage.sl_customer_account (
    customer_id               integer PRIMARY KEY,
    customer_account_number   varchar(10) NOT NULL UNIQUE,
    customer_name             varchar(80) NOT NULL,
    channel                   varchar(30) NOT NULL,
    state_province            varchar(2) NOT NULL,
    country                   varchar(40) NOT NULL,
    payment_terms_days        integer NOT NULL,
    credit_limit_usd          numeric(12,2) NOT NULL,
    account_on_hold           boolean NOT NULL
);
CREATE TABLE sage.stock_item (
    item_id               integer PRIMARY KEY,
    item_code             varchar(20) NOT NULL UNIQUE,
    item_name             varchar(120) NOT NULL,
    product_group_id      integer NOT NULL REFERENCES sage.product_group(product_group_id),
    unit_of_measure       varchar(10) NOT NULL,
    carton_quantity       integer NOT NULL,
    standard_cost_usd     numeric(10,2) NOT NULL,
    selling_price_usd     numeric(10,2) NOT NULL,
    lifecycle_status      varchar(15) NOT NULL,
    launch_date           date NOT NULL,
    discontinued_date     date,
    primary_supplier_id   integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
    abc_class             char(1) NOT NULL
);
CREATE TABLE sage.stock_item_material (
    item_id       integer NOT NULL REFERENCES sage.stock_item(item_id),
    material_id   integer NOT NULL REFERENCES sage.raw_material(material_id),
    kg_per_unit   numeric(8,3) NOT NULL,
    PRIMARY KEY (item_id, material_id)
);
CREATE TABLE sage.stock_item_supplier (
    item_supplier_id            integer PRIMARY KEY,
    item_id                     integer NOT NULL REFERENCES sage.stock_item(item_id),
    supplier_id                 integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
    supplier_item_code          varchar(30) NOT NULL,
    unit_price_usd              numeric(10,2) NOT NULL,
    minimum_order_quantity      integer NOT NULL,
    production_lead_time_days   integer NOT NULL,
    transit_days                integer NOT NULL,
    total_lead_time_days        integer NOT NULL,
    is_preferred                boolean NOT NULL,
    price_valid_from            date NOT NULL,
    UNIQUE (item_id, supplier_id)
);
CREATE TABLE sage.warehouse_item (
    warehouse_item_id        integer PRIMARY KEY,
    item_id                  integer NOT NULL REFERENCES sage.stock_item(item_id),
    warehouse_id             integer NOT NULL REFERENCES sage.warehouse(warehouse_id),
    quantity_on_hand         integer NOT NULL,
    quantity_allocated       integer NOT NULL,
    reorder_level            integer NOT NULL,
    last_stock_count_date    date NOT NULL,
    UNIQUE (item_id, warehouse_id)
);
CREATE TABLE sage.sop_order (
    sop_order_id              integer PRIMARY KEY,
    document_no               varchar(12) NOT NULL UNIQUE,
    customer_id               integer NOT NULL REFERENCES sage.sl_customer_account(customer_id),
    document_date             date NOT NULL,
    requested_delivery_date   date NOT NULL,
    order_status              varchar(20) NOT NULL
);
CREATE TABLE sage.sop_order_line (
    sop_order_line_id         integer PRIMARY KEY,
    sop_order_id              integer NOT NULL REFERENCES sage.sop_order(sop_order_id),
    item_id                   integer NOT NULL REFERENCES sage.stock_item(item_id),
    warehouse_id              integer NOT NULL REFERENCES sage.warehouse(warehouse_id),
    quantity_ordered          integer NOT NULL,
    quantity_despatched       integer NOT NULL,
    unit_selling_price_usd    numeric(10,2) NOT NULL,
    line_total_usd            numeric(12,2) NOT NULL,
    promised_delivery_date    date NOT NULL,
    despatch_date             date,
    line_status               varchar(20) NOT NULL
);
CREATE TABLE sage.sl_transaction (
    sl_transaction_id         integer PRIMARY KEY,
    customer_id               integer NOT NULL REFERENCES sage.sl_customer_account(customer_id),
    transaction_type          varchar(12) NOT NULL,
    document_no               varchar(12) NOT NULL UNIQUE,
    sop_order_id              integer REFERENCES sage.sop_order(sop_order_id),
    transaction_date          date NOT NULL,
    due_date                  date,
    amount_usd                numeric(12,2) NOT NULL,
    outstanding_usd           numeric(12,2) NOT NULL,
    status                    varchar(12) NOT NULL,
    paid_date                 date
);
CREATE TABLE sage.pop_order (
    pop_order_id     integer PRIMARY KEY,
    document_no      varchar(12) NOT NULL UNIQUE,
    supplier_id      integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
    document_date    date NOT NULL,
    order_status     varchar(20) NOT NULL,
    incoterms        varchar(10) NOT NULL,
    buyer            varchar(40) NOT NULL
);
CREATE TABLE sage.pop_shipment (
    shipment_id             integer PRIMARY KEY,
    container_number        varchar(15) NOT NULL UNIQUE,
    vessel_name             varchar(40) NOT NULL,
    supplier_id             integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
    port_of_loading         varchar(40) NOT NULL,
    port_of_discharge       varchar(40) NOT NULL,
    original_etd            date NOT NULL,
    original_eta            date NOT NULL,
    actual_departure_date   date,
    current_eta             date NOT NULL,
    actual_arrival_date     date,
    shipment_status         varchar(20) NOT NULL,
    delay_days              integer NOT NULL,
    delay_reason            varchar(80)
);
CREATE TABLE sage.pop_order_line (
    pop_order_line_id        integer PRIMARY KEY,
    pop_order_id             integer NOT NULL REFERENCES sage.pop_order(pop_order_id),
    item_id                  integer NOT NULL REFERENCES sage.stock_item(item_id),
    warehouse_id             integer NOT NULL REFERENCES sage.warehouse(warehouse_id),
    shipment_id              integer REFERENCES sage.pop_shipment(shipment_id),
    quantity_ordered         integer NOT NULL,
    quantity_received        integer NOT NULL,
    unit_buying_price_usd    numeric(10,2) NOT NULL,
    line_total_usd           numeric(12,2) NOT NULL,
    promised_ship_date       date NOT NULL,
    promised_arrival_date    date NOT NULL,
    expected_arrival_date    date NOT NULL,
    line_status              varchar(20) NOT NULL
);
CREATE TABLE sage.pop_receipt (
    receipt_id           integer PRIMARY KEY,
    pop_order_line_id    integer NOT NULL REFERENCES sage.pop_order_line(pop_order_line_id),
    warehouse_id         integer NOT NULL REFERENCES sage.warehouse(warehouse_id),
    receipt_date         date NOT NULL,
    quantity_received    integer NOT NULL,
    quantity_rejected    integer NOT NULL
);
CREATE INDEX ix_sop_order_line_item ON sage.sop_order_line(item_id);
CREATE INDEX ix_sop_order_date ON sage.sop_order(document_date);
CREATE INDEX ix_pop_order_line_item ON sage.pop_order_line(item_id);
CREATE INDEX ix_pop_order_line_status ON sage.pop_order_line(line_status);
CREATE INDEX ix_pop_receipt_line ON sage.pop_receipt(pop_order_line_id);
CREATE INDEX ix_sl_transaction_customer ON sage.sl_transaction(customer_id);

CREATE SCHEMA kdapt_plan;
COMMENT ON SCHEMA kdapt_plan IS 'KDAPT supply-planning outputs (written by run_planning.py).';
CREATE TABLE kdapt_plan.planning_parameter (
    parameter_name   varchar(40) PRIMARY KEY,
    parameter_value  numeric(12,4) NOT NULL,
    unit             varchar(20) NOT NULL,
    description      varchar(200) NOT NULL,
    updated_at       timestamp NOT NULL DEFAULT now()
);
"""

# Table/column comments become model/column descriptions in wren-ui (the AI
# reads them), so they explain business meaning, units and status values.
COMMENTS = """
COMMENT ON TABLE sage.product_group IS 'Product groups (categories) such as Kitchenware or Christmas & Holiday, with their seasonality profile.';
COMMENT ON TABLE sage.warehouse IS 'Distribution centers that hold stock (East Coast NJ, West Coast CA).';
COMMENT ON TABLE sage.raw_material IS 'Raw materials used in products (polypropylene, copper, steel, ...), with base price per kg.';
COMMENT ON TABLE sage.raw_material_price IS 'Monthly raw material price per kg (USD) and price index (base 100) - use for material cost trends.';
COMMENT ON TABLE sage.pl_supplier_account IS 'Purchase ledger: the factories/suppliers we buy from, with lead times, capacity and payment terms.';
COMMENT ON COLUMN sage.pl_supplier_account.transit_days IS 'Typical days from departure at the port of loading to arrival in the US.';
COMMENT ON TABLE sage.supplier_material_stock IS 'Raw material stock held at each factory and weeks of cover; stock_status Low/Critical means the factory may not be able to produce.';
COMMENT ON TABLE sage.sl_customer_account IS 'Sales ledger customer accounts (US retailers plus Canadian/Mexican export accounts), with credit limit, payment terms and credit hold flag.';
COMMENT ON COLUMN sage.sl_customer_account.account_on_hold IS 'True when the customer is on credit hold (over the credit limit or invoices 60+ days overdue).';
COMMENT ON TABLE sage.stock_item IS 'Stock items (SKUs) with product group, ABC class, lifecycle status, standard cost and selling price.';
COMMENT ON TABLE sage.stock_item_material IS 'Bill of raw materials per SKU: kg of each raw material per unit.';
COMMENT ON TABLE sage.stock_item_supplier IS 'Which factories can supply each SKU, the preferred one, unit buying price, MOQ and lead time.';
COMMENT ON TABLE sage.warehouse_item IS 'Current stock per SKU per warehouse: quantity on hand (SOH), allocated quantity and the static Sage reorder level.';
COMMENT ON TABLE sage.sop_order IS 'Sales order headers (customer orders).';
COMMENT ON TABLE sage.sop_order_line IS 'Sales order lines: quantity ordered/despatched, selling price and line value. line_status Despatched = shipped (history), Open = committed future order.';
COMMENT ON TABLE sage.sl_transaction IS 'Receivables ledger: customer invoices and payments. Invoices have a due date and outstanding amount; status Open = unpaid, Paid = settled. Payments are negative amounts.';
COMMENT ON COLUMN sage.sl_transaction.outstanding_usd IS 'Amount still unpaid on an invoice (USD). Overdue = outstanding > 0 and due_date before today.';
COMMENT ON TABLE sage.pop_order IS 'Purchase order headers placed with factories.';
COMMENT ON TABLE sage.pop_shipment IS 'Ocean containers / truck shipments carrying purchase order lines: original vs current ETA, delay days and reason, shipment status (At Sea, Arrived Port, Delivered, In Transit).';
COMMENT ON TABLE sage.pop_order_line IS 'Purchase order lines (stock on order, SOO): quantity ordered/received, buying price, promised and expected arrival dates. line_status Placed/Confirmed/In Production/Shipped/At Port are open; Received is closed.';
COMMENT ON TABLE sage.pop_receipt IS 'Goods receipts at our warehouses against purchase order lines, including rejected quantity (quality).';
COMMENT ON TABLE kdapt_plan.planning_parameter IS 'Editable planning settings (service level, cover targets, thresholds, factory score weights). as_of_date_yyyymmdd is the planning date.';
"""

TABLE_ORDER = [
    "product_group", "warehouse", "raw_material", "raw_material_price", "pl_supplier_account",
    "supplier_material_stock", "sl_customer_account", "stock_item", "stock_item_material",
    "stock_item_supplier", "warehouse_item", "sop_order", "sop_order_line", "sl_transaction", "pop_shipment",
    "pop_order", "pop_order_line", "pop_receipt",
]


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
# monday, season_curve, nb_sample, round_up: demo_common.timeseries


# ─────────────────────────────────────────────────────────────────────────────
# Generator
# ─────────────────────────────────────────────────────────────────────────────
class Generator:
    def __init__(self, n_skus: int, as_of: dt.date):
        self.rng = np.random.default_rng(SEED)
        self.n = n_skus
        self.as_of = as_of
        self.current_week = monday(as_of)
        # complete history weeks: Monday .. Sunday strictly before the current week
        self.hist_weeks = pd.date_range(HISTORY_START, self.current_week - dt.timedelta(days=7), freq="7D").date
        self.fut_weeks = [self.current_week + dt.timedelta(days=7 * i) for i in range(FUTURE_WEEKS)]
        self.T = len(self.hist_weeks)
        self.tables: dict[str, pd.DataFrame] = {}

    # ── master data ─────────────────────────────────────────────────────────
    def build_masters(self):
        rng = self.rng
        self.tables["product_group"] = pd.DataFrame(
            [(i + 1, c, n, p) for i, (c, n, p, _, _) in enumerate(PRODUCT_GROUPS)],
            columns=["product_group_id", "code", "name", "seasonality_profile"])
        self.group_id = {c: i + 1 for i, (c, *_rest) in enumerate(PRODUCT_GROUPS)}
        self.tables["warehouse"] = pd.DataFrame(
            [(i + 1, c, n, city) for i, (c, n, city, _) in enumerate(WAREHOUSES)],
            columns=["warehouse_id", "code", "name", "city"])
        self.wh_share = np.array([w[3] for w in WAREHOUSES])

        self.tables["raw_material"] = pd.DataFrame(
            [(i + 1, c, n, u, p) for i, (c, n, u, p, _) in enumerate(RAW_MATERIALS)],
            columns=["material_id", "code", "name", "unit", "base_price_usd_per_kg"])
        self.material_id = {m[0]: i + 1 for i, m in enumerate(RAW_MATERIALS)}

        # monthly price path per material
        months = pd.date_range(HISTORY_START.replace(day=1), self.as_of.replace(day=1), freq="MS").date
        rows, self.material_rise_3m = [], {}
        for i, (code, _n, _u, base, shape) in enumerate(RAW_MATERIALS):
            idx = 100.0
            path = []
            for m_i, _m in enumerate(months):
                remaining = len(months) - m_i
                drift = {"flat": 0.0, "mild_up": 0.004, "rising": 0.012}.get(shape, 0.0)
                if shape == "spike":
                    drift = 0.072 if remaining <= 3 else -0.002
                idx *= 1 + drift + rng.normal(0, 0.012)
                path.append(idx)
            for m, v in zip(months, path):
                rows.append((i + 1, m, round(base * v / 100, 3), round(v, 2)))
            self.material_rise_3m[code] = path[-1] / path[-4] - 1 if len(path) >= 4 else 0
        self.tables["raw_material_price"] = pd.DataFrame(
            rows, columns=["material_id", "price_month", "price_usd_per_kg", "price_index"])

        sup_rows = []
        for i, f in enumerate(FACTORIES):
            acct, name, country, city, port, _groups, prod, transit, _ot, _rej, _pf, cap, _flag = f
            cert = rng.choice(["ISO 9001", "BSCI", "ISO 9001 / BSCI", "SMETA", None], p=[.3, .25, .25, .1, .1])
            sup_rows.append((i + 1, acct, name, country, city, port, prod, transit, cap, "USD",
                             int(rng.choice([30, 45, 60, 90])), cert, True))
        self.tables["pl_supplier_account"] = pd.DataFrame(sup_rows, columns=[
            "supplier_id", "supplier_account_number", "supplier_name", "country", "city", "port_of_loading",
            "production_lead_time_days", "transit_days", "monthly_capacity_units", "currency",
            "payment_terms_days", "quality_certification", "is_active"])
        self.sup = {f[0]: dict(id=i + 1, groups=f[5], prod=f[6], transit=f[7], on_time=f[8], reject=f[9],
                               price_factor=f[10], cap=f[11], flag=f[12], port=f[4], country=f[2])
                    for i, f in enumerate(FACTORIES)}
        self.sup_by_id = {v["id"]: dict(v, acct=k) for k, v in self.sup.items()}

        cust_rows = []
        for i, (name, channel, size, state) in enumerate(CUSTOMERS):
            country = EXPORT_COUNTRY.get(name, "United States")
            terms = 30 if channel == "Online Marketplace" else int(rng.choice([30, 45, 60], p=[.5, .3, .2]))
            # credit limit is re-based on actual trading in build_receivables
            cust_rows.append((i + 1, f"C{1000 + i + 1}", name, channel, state, country, terms,
                              float(size * 35000), False))
        self.tables["sl_customer_account"] = pd.DataFrame(cust_rows, columns=[
            "customer_id", "customer_account_number", "customer_name", "channel", "state_province", "country",
            "payment_terms_days", "credit_limit_usd", "account_on_hold"])
        # typical days paid after the due date, per customer (export accounts pay slower)
        self.cust_pay_late = (np.clip(rng.normal(3, 5, len(CUSTOMERS)), -3, 15)
                              + np.array([5.0 if c[1] == "Export" else 0.0 for c in CUSTOMERS]))
        w = np.array([c[2] for c in CUSTOMERS], dtype=float)
        self.cust_weight = w / w.sum()
        self.cust_discount = rng.uniform(0.0, 0.12, len(CUSTOMERS))

    # ── items ───────────────────────────────────────────────────────────────
    def build_items(self):
        rng = self.rng
        shares = np.array([g[3] for g in PRODUCT_GROUPS])
        counts = np.floor(shares / shares.sum() * self.n).astype(int)
        counts[0] += self.n - counts.sum()
        items = []
        for (gcode, gname, profile, _s, materials), cnt in zip(PRODUCT_GROUPS, counts):
            bases = BASE_PRODUCTS[gcode]
            seen = set()
            while len([x for x in items if x["group"] == gcode]) < cnt:
                b_name, cost_rng, dmult = bases[rng.integers(len(bases))]
                dims = rng.choice(list(VARIANTS), size=rng.integers(1, 3), replace=False)
                variant = " ".join(str(rng.choice(VARIANTS[d])) for d in sorted(dims))
                name = f"{b_name} {variant}"
                if name in seen:
                    continue
                seen.add(name)
                cost = round(float(rng.uniform(*cost_rng)), 2)
                items.append(dict(group=gcode, profile=profile, name=name, cost=cost, dmult=dmult,
                                  materials=materials))
        rng.shuffle(items)
        self.items = items
        n = len(items)

        # demand scale: lognormal base weekly units, skewed so a few SKUs dominate
        base = rng.lognormal(mean=3.2, sigma=1.15, size=n) * np.array([it["dmult"] for it in items])
        self.base = np.clip(base, 0.6, 2500)
        self.trend = rng.normal(0.04, 0.14, n)  # annual growth rate

        # lifecycle
        life = np.array(["Active"] * n, dtype=object)
        idx = rng.permutation(n)
        new_idx, disc_idx = idx[: int(0.06 * n)], idx[int(0.06 * n): int(0.10 * n)]
        life[new_idx] = "New"
        life[disc_idx] = "Discontinued"
        self.life = life
        self.launch = np.empty(n, dtype=object)
        for i in range(n):
            self.launch[i] = HISTORY_START - dt.timedelta(days=int(rng.integers(60, 1500)))
        for i in new_idx:
            self.launch[i] = self.current_week - dt.timedelta(weeks=int(rng.integers(10, 40)))
        self.disc_date = np.array([None] * n, dtype=object)
        for i in disc_idx:
            self.disc_date[i] = self.current_week - dt.timedelta(weeks=int(rng.integers(8, 26)))

        # suppliers per item: eligible factories by group; 1-3 suppliers; preferred first
        self.item_suppliers = []
        for it in items:
            eligible = [k for k, v in self.sup.items() if it["group"] in v["groups"]]
            k = int(rng.choice([1, 2, 3], p=[0.35, 0.45, 0.20]))
            # storyline: most PP-heavy STO/CLN items have Ningbo Hengda as preferred
            if it["group"] in ("STO", "CLN") and "NBH001" in eligible and rng.random() < 0.55:
                chosen = ["NBH001"] + list(rng.choice([e for e in eligible if e != "NBH001"],
                                                      size=min(k, len(eligible)) - 1, replace=False))
                if "VNH011" in eligible and "VNH011" not in chosen and rng.random() < 0.7:
                    chosen = chosen[:2] + ["VNH011"] if len(chosen) >= 2 else chosen + ["VNH011"]
            elif it["group"] == "XMS" and "YWF007" in eligible and rng.random() < 0.6:
                chosen = ["YWF007"] + list(rng.choice([e for e in eligible if e != "YWF007"],
                                                      size=min(k, len(eligible)) - 1, replace=False))
            else:
                chosen = list(rng.choice(eligible, size=min(k, len(eligible)), replace=False))
            self.item_suppliers.append(chosen)

    # ── demand ──────────────────────────────────────────────────────────────
    def demand_mean(self, weeks: list[dt.date], promo: bool) -> np.ndarray:
        rng = self.rng
        n = len(self.items)
        woy = np.array([w.isocalendar()[1] for w in weeks])
        woy = np.minimum(woy, 52)
        t_years = np.array([(w - self.current_week).days / 365.25 for w in weeks])
        mu = np.zeros((n, len(weeks)))
        for i, it in enumerate(self.items):
            s = season_curve(it["profile"], woy)
            tr = (1 + self.trend[i]) ** t_years
            m = self.base[i] * s * tr
            # lifecycle shaping
            launch = self.launch[i]
            age_w = np.array([(w - launch).days / 7 for w in weeks])
            m = np.where(age_w < 0, 0, m * np.clip(age_w / 8, 0.15, 1))
            if self.disc_date[i] is not None:
                since = np.array([(w - self.disc_date[i]).days / 7 for w in weeks])
                m = np.where(since > 0, m * np.maximum(0.03, np.exp(-since / 3)), m)
            if promo:
                for _ in range(rng.poisson(1.6 * len(weeks) / 52)):
                    p0 = rng.integers(len(weeks))
                    m[p0: p0 + rng.integers(1, 3)] *= rng.uniform(1.8, 3.0)
            mu[i] = m
        return mu

    def build_demand(self):
        self.mu_hist = self.demand_mean(list(self.hist_weeks), promo=True)
        self.qty_hist = nb_sample(self.rng, self.mu_hist)
        self.mu_fut = self.demand_mean(self.fut_weeks, promo=False)
        # ABC by last-52-week revenue
        price = np.array([it["cost"] for it in self.items]) * self.rng.uniform(1.7, 2.6, len(self.items))
        self.price = np.round(price, 2)
        rev = (self.qty_hist[:, -52:].sum(axis=1)) * self.price
        order = np.argsort(-rev)
        cum = np.cumsum(rev[order]) / max(rev.sum(), 1)
        abc = np.empty(len(self.items), dtype=object)
        abc[order] = np.where(cum <= 0.70, "A", np.where(cum <= 0.90, "B", "C"))
        self.abc = abc

    # ── item tables ─────────────────────────────────────────────────────────
    def build_item_tables(self):
        rng = self.rng
        item_rows, mat_rows, sup_rows = [], [], []
        isid = 0
        self.lead_days = {}  # (item_idx, supplier_acct) -> (prod, transit, price, moq)
        for i, it in enumerate(self.items):
            gcode = it["group"]
            seq = sum(1 for x in self.items[: i + 1] if x["group"] == gcode)
            carton = int(rng.choice([4, 6, 8, 12, 24, 36, 48]))
            pref = self.item_suppliers[i][0]
            item_rows.append((i + 1, f"{gcode}-{seq:04d}", it["name"], self.group_id[gcode], "Each", carton,
                              it["cost"], float(self.price[i]), self.life[i], self.launch[i],
                              self.disc_date[i], self.sup[pref]["id"], self.abc[i]))
            for mcode, (lo, hi) in it["materials"]:
                if rng.random() < 0.85 or mcode == it["materials"][0][0]:
                    mat_rows.append((i + 1, self.material_id[mcode], round(float(rng.uniform(lo, hi)), 3)))
            for rank, acct in enumerate(self.item_suppliers[i]):
                s = self.sup[acct]
                isid += 1
                prod = int(s["prod"] + rng.integers(-5, 8))
                transit = int(s["transit"])  # port-to-port leg is per factory
                price = round(it["cost"] * s["price_factor"] * rng.uniform(0.95, 1.06), 2)
                moq = int(round_up(max(carton * 10, self.base[i] * rng.uniform(2, 6)), carton))
                self.lead_days[(i, acct)] = (prod, transit, price, moq)
                sup_rows.append((isid, i + 1, s["id"], f"{acct}-{rng.integers(10000, 99999)}", price, moq,
                                 prod, transit, prod + transit, rank == 0,
                                 self.current_week - dt.timedelta(days=int(rng.integers(30, 400)))))
        self.tables["stock_item"] = pd.DataFrame(item_rows, columns=[
            "item_id", "item_code", "item_name", "product_group_id", "unit_of_measure", "carton_quantity",
            "standard_cost_usd", "selling_price_usd", "lifecycle_status", "launch_date", "discontinued_date",
            "primary_supplier_id", "abc_class"])
        self.carton = self.tables["stock_item"]["carton_quantity"].to_numpy()
        self.tables["stock_item_material"] = pd.DataFrame(mat_rows, columns=["item_id", "material_id", "kg_per_unit"])
        self.tables["stock_item_supplier"] = pd.DataFrame(sup_rows, columns=[
            "item_supplier_id", "item_id", "supplier_id", "supplier_item_code", "unit_price_usd",
            "minimum_order_quantity", "production_lead_time_days", "transit_days", "total_lead_time_days",
            "is_preferred", "price_valid_from"])

        # supplier raw-material stock (storyline: Hengda critical on PP, Everbright low on copper)
        rows = []
        for acct, s in self.sup.items():
            mats = sorted({m for g in s["groups"] for m, _ in dict((pg[0], pg[4]) for pg in PRODUCT_GROUPS)[g]})
            for mcode in mats:
                usage = float(rng.uniform(800, 6000))
                status_draw = rng.random()
                cover = rng.uniform(6, 14) if status_draw < 0.93 else rng.uniform(3, 5.5)
                if acct == "NBH001" and mcode == "PP":
                    cover = 1.4
                if acct == "SZE003" and mcode == "CU":
                    cover = 3.2
                status = "Critical" if cover < 2.5 else ("Low" if cover < 6 else "OK")
                rows.append((s["id"], self.material_id[mcode], round(usage * cover, 1), round(usage, 1),
                             round(cover, 1), status, self.as_of))
        self.tables["supplier_material_stock"] = pd.DataFrame(rows, columns=[
            "supplier_id", "material_id", "available_kg", "weekly_usage_kg", "weeks_of_cover", "stock_status",
            "as_of_date"])

    # ── sales orders ────────────────────────────────────────────────────────
    def build_sales(self):
        rng = self.rng
        n_c = len(CUSTOMERS)
        header_key, lines = {}, []
        line_id = 0
        wh_ids = np.arange(1, len(WAREHOUSES) + 1)
        for i in range(len(self.items)):
            q_row = self.qty_hist[i]
            nz = np.nonzero(q_row)[0]
            for t in nz:
                q = int(q_row[t])
                n_lines = int(min(q, 1 + rng.poisson(min(3.5, q / 40))))
                custs = rng.choice(n_c, size=min(n_lines, n_c), replace=False, p=self.cust_weight)
                split = rng.multinomial(q, np.ones(len(custs)) / len(custs))
                week = self.hist_weeks[t]
                for c, qq in zip(custs, split):
                    if qq <= 0:
                        continue
                    key = (int(c), t)
                    if key not in header_key:
                        header_key[key] = len(header_key) + 1
                    line_id += 1
                    unit = round(float(self.price[i] * (1 - self.cust_discount[c])), 2)
                    doc = week + dt.timedelta(days=int(rng.integers(0, 5)))
                    lines.append((line_id, header_key[key], i + 1, int(rng.choice(wh_ids, p=self.wh_share)),
                                  int(qq), int(qq), unit, round(unit * qq, 2), doc + dt.timedelta(days=7),
                                  doc + dt.timedelta(days=int(rng.integers(1, 5))), "Despatched"))
        # open (committed) orders for the next 6 weeks — forecast consumption input
        frac = np.array([0.55, 0.35, 0.22, 0.12, 0.06, 0.03])
        frac_xmas = np.array([0.85, 0.65, 0.45, 0.30, 0.18, 0.08])
        self.committed = np.zeros((len(self.items), FUTURE_WEEKS))
        for i, it in enumerate(self.items):
            f = frac_xmas if it["group"] == "XMS" else frac
            for w in range(6):
                q = int(rng.poisson(self.mu_fut[i, w] * f[w]))
                if q <= 0:
                    continue
                c = int(rng.choice(n_c, p=self.cust_weight))
                key = (c, self.T + w)  # future week bucket
                if key not in header_key:
                    header_key[key] = len(header_key) + 1
                line_id += 1
                unit = round(float(self.price[i] * (1 - self.cust_discount[c])), 2)
                lines.append((line_id, header_key[key], i + 1, 1, q, 0, unit, round(unit * q, 2),
                              self.fut_weeks[w] + dt.timedelta(days=int(rng.integers(0, 5))), None, "Open"))
                self.committed[i, w] += q
        headers = []
        for (c, t), hid in header_key.items():
            if t < self.T:
                d = self.hist_weeks[t] + dt.timedelta(days=int(rng.integers(0, 5)))
                headers.append((hid, f"SO{100000 + hid}", c + 1, d, d + dt.timedelta(days=7), "Despatched"))
            else:
                w = t - self.T
                d = self.as_of - dt.timedelta(days=int(rng.integers(1, 14)))
                headers.append((hid, f"SO{100000 + hid}", c + 1, d, self.fut_weeks[w] + dt.timedelta(days=3), "Open"))
        self.tables["sop_order"] = pd.DataFrame(headers, columns=[
            "sop_order_id", "document_no", "customer_id", "document_date", "requested_delivery_date", "order_status"])
        self.tables["sop_order_line"] = pd.DataFrame(lines, columns=[
            "sop_order_line_id", "sop_order_id", "item_id", "warehouse_id", "quantity_ordered", "quantity_despatched",
            "unit_selling_price_usd", "line_total_usd", "promised_delivery_date", "despatch_date", "line_status"])

    # ── receivables (sales ledger) ──────────────────────────────────────────
    def build_receivables(self):
        """Invoices for despatched orders and the payments that settled them.

        Each customer pays a typical number of days after the due date; the
        planted SLOW_PAYER started paying later ~7 months ago and has all but
        stopped paying for the last ~4 months, leaving 30-120 day overdue buckets.
        Invoices whose payment date falls after --as-of are still open.
        Credit limits are set from actual trading (about 1.5x a normal open
        balance), so only genuinely slow payers exceed them.
        """
        rng = self.rng
        lines = self.tables["sop_order_line"]
        desp = lines[lines.line_status == "Despatched"]
        totals = desp.groupby("sop_order_id").agg(amount=("line_total_usd", "sum"),
                                                  despatched=("despatch_date", "max"))
        order_cust = self.tables["sop_order"].set_index("sop_order_id")["customer_id"]
        ca = self.tables["sl_customer_account"]
        terms = dict(zip(ca.customer_id, ca.payment_terms_days))
        slow_id = int(ca.loc[ca.customer_name == SLOW_PAYER, "customer_id"].iloc[0])
        ramp_start = self.as_of - dt.timedelta(days=200)

        rows, tid = [], 0
        for oid, r in totals.sort_values("despatched").iterrows():
            c = int(order_cust[oid])
            inv_date = r.despatched
            due = inv_date + dt.timedelta(days=int(terms[c]))
            late = self.cust_pay_late[c - 1] + rng.normal(0, 4)
            if c == slow_id and inv_date >= ramp_start:
                # slips over ~3 months, then ~120 days late (effectively unpaid)
                late += 10 + 110 * min(1.0, (inv_date - ramp_start).days / 90)
            paid = due + dt.timedelta(days=int(round(max(late, -5))))
            amount = round(float(r.amount), 2)
            tid += 1
            if paid <= self.as_of:
                rows.append((tid, c, "Invoice", f"SI{300000 + tid}", int(oid), inv_date, due, amount, 0.0,
                             "Paid", paid))
                tid += 1
                rows.append((tid, c, "Payment", f"RC{400000 + tid}", None, paid, None, -amount, 0.0,
                             "Allocated", None))
            else:
                rows.append((tid, c, "Invoice", f"SI{300000 + tid}", int(oid), inv_date, due, amount, amount,
                             "Open", None))
        df = pd.DataFrame(rows, columns=[
            "sl_transaction_id", "customer_id", "transaction_type", "document_no", "sop_order_id",
            "transaction_date", "due_date", "amount_usd", "outstanding_usd", "status", "paid_date"])
        df["sop_order_id"] = df["sop_order_id"].astype("Int64")
        self.tables["sl_transaction"] = df

        # credit limit ~1.5x the open balance a customer paying on terms would carry
        inv = df[df.transaction_type == "Invoice"]
        recent = inv[inv.transaction_date >= self.as_of - dt.timedelta(days=182)]
        monthly = recent.groupby("customer_id").amount_usd.sum() / 6
        ca["credit_limit_usd"] = [
            float(max(10000, np.ceil(1.5 * monthly.get(cid, 0) * (t / 30 + 1) / 5000) * 5000))
            for cid, t in zip(ca.customer_id, ca.payment_terms_days)]
        open_inv = inv[inv.outstanding_usd > 0]
        balance = open_inv.groupby("customer_id").outstanding_usd.sum()
        overdue60 = open_inv[open_inv.due_date < self.as_of - dt.timedelta(days=60)].groupby("customer_id").size()
        ca["account_on_hold"] = [bool(balance.get(cid, 0) > lim or overdue60.get(cid, 0) > 0)
                                 for cid, lim in zip(ca.customer_id, ca.credit_limit_usd)]

    # ── purchasing: history + open pipeline ─────────────────────────────────
    def on_time_prob(self, acct: str, when: dt.date) -> float:
        s = self.sup[acct]
        p = s["on_time"]
        if s["flag"] == "deteriorating" and when >= self.current_week - dt.timedelta(weeks=26):
            p = 0.55
        if s["flag"] == "xmas_late" and when >= self.current_week - dt.timedelta(weeks=10):
            p = 0.45
        return p

    def build_purchasing(self):
        rng = self.rng
        n = len(self.items)
        # 1) scenario per SKU (drives on-hand + open pipeline)
        scen = np.array(["healthy"] * n, dtype=object)
        active = np.where(self.life == "Active")[0]
        xmas = [i for i in active if self.items[i]["group"] == "XMS"]
        rng.shuffle(xmas)
        scen[xmas[: int(0.35 * len(xmas))]] = "xmas_short"
        rest = [i for i in active if scen[i] == "healthy"]
        rng.shuffle(rest)
        ab = [i for i in rest if self.abc[i] in ("A", "B")]
        c_items = [i for i in rest if self.abc[i] == "C"]
        scen[ab[:30]] = "critical"
        scen[ab[30:110]] = "at_risk"
        scen[c_items[:55]] = "excess"
        scen[self.life == "Discontinued"] = "discontinued"
        scen[self.life == "New"] = "new"
        self.scenario = scen

        avg8 = self.mu_fut[:, :8].mean(axis=1) + 0.05
        cover = {
            "healthy": (4, 9), "critical": (0.4, 1.8), "at_risk": (3.0, 5.0), "excess": (35, 70),
            "xmas_short": (0.8, 2.2), "discontinued": (3, 25), "new": (3, 7),
        }
        # starting stock for the simple scenarios; healthy / new / at-risk are rebuilt below
        self.on_hand = np.array([int(avg8[i] * rng.uniform(*cover[scen[i]])) for i in range(n)])

        po_lines, receipts, shipments, po_headers = [], [], [], {}
        line_id = receipt_id = 0
        ship_key = {}

        def shipment_for(acct, etd, eta, status, delay, reason, actual_dep, actual_arr, cur_eta):
            key = (acct, etd, status, delay)
            if key not in ship_key:
                sid = len(ship_key) + 1
                ship_key[key] = sid
                s = self.sup[acct]
                shipments.append(dict(
                    shipment_id=sid, container_number=f"KDPU{3100000 + sid * 7:07d}",  # unique per shipment
                    vessel_name=str(rng.choice(VESSELS)) if s["port"] != "Road freight" else "Truck",
                    supplier_id=s["id"], port_of_loading=s["port"],
                    port_of_discharge=str(rng.choice(PORTS_OF_DISCHARGE)) if s["port"] != "Road freight" else ROAD_BORDER_CROSSING,
                    original_etd=etd, original_eta=eta, actual_departure_date=actual_dep, current_eta=cur_eta,
                    actual_arrival_date=actual_arr, shipment_status=status, delay_days=int(delay), delay_reason=reason))
            return ship_key[key]

        sail_day = {acct: k % 5 for k, acct in enumerate(self.sup)}

        def sailing(acct, target_eta):
            """Snap to the factory's weekly sailing so lines share containers."""
            transit = self.sup[acct]["transit"]
            etd = monday(target_eta - dt.timedelta(days=transit)) + dt.timedelta(days=sail_day[acct])
            return etd, etd + dt.timedelta(days=transit)

        def header_for(acct, doc_date, status):
            key = (acct, monday(doc_date), status)
            if key not in po_headers:
                po_headers[key] = len(po_headers) + 1
            return po_headers[key]

        # 2) history: replenish every 6-10 weeks, fully received
        sailing_delay: dict = {}
        for i in range(n):
            sups = self.item_suppliers[i]
            cycle = int(rng.integers(6, 11))
            t = int(rng.integers(0, cycle))
            while t < self.T - 2:
                acct = sups[0] if (len(sups) == 1 or rng.random() < 0.8) else str(rng.choice(sups[1:]))
                prod, transit, price, moq = self.lead_days[(i, acct)]
                qty = round_up(self.qty_hist[i, t: t + cycle].sum() * rng.uniform(0.95, 1.15), self.carton[i])
                if qty <= 0:
                    t += cycle
                    continue
                etd, eta = sailing(acct, self.hist_weeks[t])
                order_date = etd - dt.timedelta(days=prod)
                if eta >= self.as_of:
                    break
                if (acct, etd) not in sailing_delay:  # one delay per container
                    late = rng.random() > self.on_time_prob(acct, eta)
                    sailing_delay[(acct, etd)] = int(4 + rng.gamma(2.0, 4.0)) if late else int(rng.integers(-2, 3))
                delay = sailing_delay[(acct, etd)]
                arr = eta + dt.timedelta(days=delay)
                if arr >= self.as_of:
                    break
                reason = ["Port congestion", "Production delay", "Vessel rolled", "Customs inspection",
                          "Late booking"][etd.toordinal() % 5] if delay > 3 else None
                sid = shipment_for(acct, etd, eta, "Delivered", max(delay, 0), reason,
                                   etd + dt.timedelta(days=max(0, delay // 2)), arr, arr)
                hid = header_for(acct, order_date, "Received")
                line_id += 1
                po_lines.append((line_id, hid, i + 1, 1 if rng.random() < self.wh_share[0] else 2, sid, qty, qty,
                                 price, round(price * qty, 2), etd, eta, arr, "Received"))
                rej_rate = self.sup[acct]["reject"] * (2.5 if self.sup[acct]["flag"] == "deteriorating"
                                                        and eta >= self.current_week - dt.timedelta(weeks=26) else 1)
                receipt_id += 1
                receipts.append((receipt_id, line_id, po_lines[-1][3], arr + dt.timedelta(days=2), qty,
                                 int(rng.binomial(qty, min(rej_rate, 0.2)))))
                t += cycle

        # 3) open pipeline designed per scenario (arrival week index relative to current week)
        delayed_containers = {}  # acct -> delay days for the planted delayed shipments
        def open_line(i, acct, arrive_w, weeks_cover, force_status=None, delay=0, reason=None):
            nonlocal line_id
            prod, transit, price, moq = self.lead_days[(i, acct)]
            etd, eta = sailing(acct, self.current_week + dt.timedelta(weeks=int(arrive_w)))
            order_date = etd - dt.timedelta(days=prod)
            if force_status:
                status = force_status
            elif etd <= self.as_of and eta > self.as_of:
                status = "Shipped"
            elif etd > self.as_of and order_date <= self.as_of - dt.timedelta(days=14):
                status = "In Production"
            elif etd > self.as_of and order_date <= self.as_of - dt.timedelta(days=5):
                status = "Confirmed"
            else:
                status = "Placed"
            if order_date > self.as_of:
                order_date = self.as_of - dt.timedelta(days=int(rng.integers(1, 6)))
                status = "Placed"
            demand = self.mu_fut[i, max(arrive_w, 0): max(arrive_w, 0) + int(weeks_cover)].sum()
            qty = max(round_up(demand, self.carton[i]), round_up(moq * 0.5, self.carton[i]))
            cur_eta = eta + dt.timedelta(days=delay)
            sid = None
            if status in ("Shipped", "At Port"):
                ship_status = "At Sea" if status == "Shipped" else "Arrived Port"
                if self.sup[acct]["port"] == "Road freight":
                    ship_status = "In Transit"
                sid = shipment_for(acct, etd, eta, ship_status, delay, reason, etd + dt.timedelta(days=1),
                                   (self.as_of - dt.timedelta(days=1)) if status == "At Port" else None, cur_eta)
            hid = header_for(acct, order_date, "Open")
            line_id += 1
            po_lines.append((line_id, hid, i + 1, 1 if rng.random() < self.wh_share[0] else 2, sid, int(qty), 0,
                             price, round(price * qty, 2), etd, eta, cur_eta, status))

        cum = np.cumsum(self.mu_fut, axis=1)

        def demand_through(i, w):  # expected demand in weeks [0, w)
            return float(cum[i, w - 1]) if w > 0 else 0.0

        for i in range(n):
            sc = scen[i]
            sups = self.item_suppliers[i]
            pref = sups[0]
            lt_w = (self.lead_days[(i, pref)][0] + self.lead_days[(i, pref)][1]) / 7
            lt = int(round(lt_w))
            m = max(avg8[i], 0.1)
            # rough safety stock the planner will want (95% service, NB noise + promo uplift)
            ss = 1.645 * 1.8 * np.sqrt(m + m * m / 6) * np.sqrt(lt_w + 2)
            if sc in ("healthy", "new"):
                # build the pipeline backwards from the week stock should first touch safety stock:
                # 3-13 weeks beyond the lead time, so the next order is still a planned one
                fb = int(min(lt + rng.uniform(3, 13), FUTURE_WEEKS - 1))
                a1 = int(rng.integers(2, 5))
                a2 = int(min(max(a1 + 2, lt + rng.integers(-1, 2)), fb - 1))
                self.on_hand[i] = int(ss + demand_through(i, a1) * rng.uniform(1.0, 1.3))
                open_line(i, pref, a1, a2 - a1)
                open_line(i, pref, a2, fb - a2)
                continue
            if sc == "at_risk":
                # dips below safety stock 1-3 weeks before a new order could land (order overdue),
                # but does not run out before the fastest lead time -> At Risk, not Critical
                fb = max(3, int(lt - rng.uniform(1, 3)))
                a1 = int(rng.integers(1, fb - 1))
                self.on_hand[i] = int(ss + demand_through(i, a1))
                open_line(i, pref, a1, fb - a1)
                continue
            if sc == "critical":
                if rng.random() < 0.6:
                    open_line(i, pref, rng.integers(6, 10), rng.uniform(3, 6))
            elif sc == "excess":
                if rng.random() < 0.5:
                    open_line(i, pref, rng.integers(3, 9), rng.uniform(10, 20))  # over-ordering red flag
            elif sc == "xmas_short":
                acct = "YWF007" if "YWF007" in sups else pref
                delay = delayed_containers.setdefault(acct, int(rng.integers(12, 20)))
                open_line(i, acct, rng.integers(1, 3), rng.uniform(1.5, 3), force_status="Shipped",
                          delay=delay, reason="Transshipment delay at Singapore")
            elif sc == "discontinued":
                if rng.random() < 0.35:
                    open_line(i, pref, rng.integers(2, 8), rng.uniform(4, 8))

        # planted: two more containers on the water delayed by port congestion
        on_time_at_sea = [s for s in shipments if s["shipment_status"] == "At Sea" and s["delay_days"] == 0
                          and s["port_of_loading"] != "Road freight"]
        for k in rng.choice(len(on_time_at_sea), size=min(2, len(on_time_at_sea)), replace=False):
            s = on_time_at_sea[int(k)]
            delay = int(rng.integers(9, 16))
            s["delay_days"], s["delay_reason"] = delay, f"Port congestion at {CONGESTED_PORT}"
            s["port_of_discharge"] = CONGESTED_PORT
            s["current_eta"] = s["original_eta"] + dt.timedelta(days=delay)
            for j, l in enumerate(po_lines):
                if l[4] == s["shipment_id"]:
                    po_lines[j] = l[:11] + (s["current_eta"],) + l[12:]

        # a few lines that arrived at port but are not yet received (in transit to DC)
        for s in shipments:
            if (s["shipment_status"] == "At Sea" and s["current_eta"] <= self.as_of + dt.timedelta(days=3)
                    and rng.random() < 0.6):
                s["shipment_status"] = "Arrived Port"
                s["actual_arrival_date"] = min(s["current_eta"], self.as_of)
                for j, l in enumerate(po_lines):
                    if l[4] == s["shipment_id"]:
                        po_lines[j] = l[:12] + ("At Port",)

        self.tables["pop_shipment"] = pd.DataFrame(shipments)
        line_cols = ["pop_order_line_id", "pop_order_id", "item_id", "warehouse_id", "shipment_id",
                     "quantity_ordered", "quantity_received", "unit_buying_price_usd", "line_total_usd",
                     "promised_ship_date", "promised_arrival_date", "expected_arrival_date", "line_status"]
        lines_df = pd.DataFrame(po_lines, columns=line_cols)
        lines_df["shipment_id"] = lines_df["shipment_id"].astype("Int64")
        self.tables["pop_order_line"] = lines_df
        self.tables["pop_receipt"] = pd.DataFrame(receipts, columns=[
            "receipt_id", "pop_order_line_id", "warehouse_id", "receipt_date", "quantity_received", "quantity_rejected"])

        # headers: status from lines; document date = earliest line order date proxy
        hdr = []
        stage = {"Placed": 0, "Confirmed": 1, "In Production": 2, "Shipped": 3, "At Port": 4, "Received": 5}
        names = {0: "Placed", 1: "Confirmed", 2: "In Production", 3: "Shipped", 4: "At Port", 5: "Received"}
        by_hdr = lines_df.groupby("pop_order_id")["line_status"].agg(lambda s: names[min(stage[x] for x in s)])
        for (acct, wk, _st), hid in po_headers.items():
            hdr.append((hid, f"PO{200000 + hid}", self.sup[acct]["id"], wk + dt.timedelta(days=int(rng.integers(0, 4))),
                        by_hdr.get(hid, "Received"), "FOB" if self.sup[acct]["port"] != "Road freight" else "DAP",
                        str(rng.choice(["J. Patel", "S. Okafor", "L. Chen", "M. Walsh"]))))
        hdr_df = pd.DataFrame(hdr, columns=["pop_order_id", "document_no", "supplier_id", "document_date",
                                            "order_status", "incoterms", "buyer"])
        # document_date must not be after the earliest ship date of its lines
        first_ship = lines_df.groupby("pop_order_id")["promised_ship_date"].min()
        hdr_df["document_date"] = [min(d, first_ship.get(h, d)) for h, d in zip(hdr_df.pop_order_id, hdr_df.document_date)]
        self.tables["pop_order"] = hdr_df

    # ── warehouse stock ─────────────────────────────────────────────────────
    def build_stock(self):
        rng = self.rng
        rows, wid = [], 0
        recent = self.qty_hist[:, -13:].mean(axis=1)
        for i in range(len(self.items)):
            split = rng.multinomial(int(self.on_hand[i]), self.wh_share) if self.on_hand[i] > 0 else [0, 0]
            committed_2w = self.committed[i, :2].sum()
            for w in range(len(WAREHOUSES)):
                wid += 1
                alloc = int(min(split[w], committed_2w * self.wh_share[w]))
                reorder_level = int(round(4 * recent[i] * self.wh_share[w]))  # Sage's static 4-week rule
                rows.append((wid, i + 1, w + 1, int(split[w]), alloc, reorder_level,
                             self.as_of - dt.timedelta(days=int(rng.integers(5, 90)))))
        self.tables["warehouse_item"] = pd.DataFrame(rows, columns=[
            "warehouse_item_id", "item_id", "warehouse_id", "quantity_on_hand", "quantity_allocated",
            "reorder_level", "last_stock_count_date"])

    def build(self):
        steps = [self.build_masters, self.build_items, self.build_demand, self.build_item_tables,
                 self.build_sales, self.build_receivables, self.build_purchasing, self.build_stock]
        for s in steps:
            t0 = time.time()
            s()
            print(f"  {s.__name__:<22} {time.time() - t0:5.1f}s")
        return self.tables


# ─────────────────────────────────────────────────────────────────────────────
# Load
# ─────────────────────────────────────────────────────────────────────────────
def generate(skus: int, as_of: dt.date, reset: bool) -> dict[str, int]:
    print(f"Generating {skus} SKUs as of {as_of} (seed {SEED}) ...")
    tables = Generator(skus, as_of).build()
    with generator_transaction(SCHEMAS, reset) as cur:
        cur.execute(DDL)
        cur.execute(COMMENTS)
        counts = {}
        for name in TABLE_ORDER:
            t0 = time.time()
            counts[name] = load_tables(cur, "sage", tables, [name])[name]
            print(f"  loaded sage.{name:<26} {counts[name]:>9,} rows {time.time() - t0:5.1f}s")
        cur.executemany(
            "INSERT INTO kdapt_plan.planning_parameter (parameter_name, parameter_value, unit, description) "
            "VALUES (%s, %s, %s, %s)", PLANNING_PARAMETERS)
        cur.execute("INSERT INTO kdapt_plan.planning_parameter VALUES ('as_of_date_yyyymmdd', %s, 'date', "
                    "'Planning date the dataset was generated for (YYYYMMDD).', now())",
                    (int(as_of.strftime("%Y%m%d")),))
        # kdapt_plan belongs to demo_reader: the Control Tower's planning runs
        # (supply-planner, connecting with wren-ui's data-source login) drop
        # and recreate its output tables and update planning_parameter.
        cur.execute("ALTER SCHEMA kdapt_plan OWNER TO demo_reader; "
                    "ALTER TABLE kdapt_plan.planning_parameter OWNER TO demo_reader; "
                    # the planner's output tables have FKs to these masters
                    "GRANT REFERENCES ON sage.stock_item, sage.pl_supplier_account, sage.pop_shipment "
                    "TO demo_reader")
        analyze(cur, ["sage"])
    print("Committed.")
    return counts


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--skus", type=int, default=1000)
    p.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    p.add_argument("--reset", action="store_true", help="drop and recreate the sage + kdapt_plan schemas")
    args = p.parse_args()
    generate(args.skus, args.as_of, args.reset)
    return 0


if __name__ == "__main__":
    sys.exit(main())
