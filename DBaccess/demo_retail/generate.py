"""
Generate the Retail demo dataset (SAP Business One-style, schema sapb1_retail).

Company: Northloom Apparel, US fashion retailer: 16 stores in TX, AZ, CO, IL
and MN plus a webstore, one distribution center. ~330 styles in seasonal
collections (SS/FW/HO) and core lines, ~2,700 style-color-size SKUs, ~2 years
of daily POS/web baskets (OINV/INV1), returns (ORIN/RIN1), purchase orders and
receipts (OPOR/POR1, OPDN/PDN1), DC-to-store transfers (OWTR/WTR1), stock per
warehouse (OITW), loyalty members (OCRD), promotions and markdowns
(user-defined tables @KD_PROMO, @KD_MARKDOWN, @KD_OTB_PLAN -> kd_promo,
kd_markdown, kd_otb_plan). Field names follow SAP B1 (itemcode, docentry,
linetotal, onhand, u_* user fields). All money USD.

Mechanics, not paint: sales are capped by what was bought/allocated (real
sell-outs and lost sales), returns come from actual sales lines, store stock
is transfers in - sales + returns.

Planted storylines (asserted at the end of every run):
  - spring outerwear (SS26) over-bought: ~38% sell-through vs ~70% plan
  - denim (FW26) bought flat across waist sizes: 32/34 sold out, 28/38/40 piling up
  - Austin store down ~25% since a competitor opened ~5 months ago
  - Marlow Wrap Dress: ~30% online returns (fit) vs ~8% in stores
  - BOGO on basic tees/tanks lifted their units but cannibalized other tops
  - loyalty members spend about twice as much per transaction
  - cold snap: knitwear surging in Mountain/Midwest stores over the last 3 weeks
  - Alpine Cable Crewneck allocated evenly: sold out in cold stores, stuck in warm ones

Usage:
    python generate.py --reset --as-of 2026-11-14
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
from demo_common.timeseries import monday, retail_day_factor, season_curve  # noqa: E402
from catalog import (  # noqa: E402
    BOGO_PROMO, COLD_REGIONS, COLORS, COMPETITOR_STORE, DC, FIRST_NAMES, GROUPS, LAST_NAMES, OVERBOUGHT,
    PROMOS, RETURN_PROBLEM_STYLE, SIZE_RUNS, STORES, STYLE_WORDS, TRANSFER_STYLE, VENDORS, WEBSTORE,
)

SEED = 20261115
# unique 3-letter color codes for item codes (first letters collide: Charcoal/Chambray)
COLOR_CODES = {c: "".join(w[0] for w in c.split())[:2].upper() + c.replace(" ", "")[-1].upper() + f"{i:02d}"
               for i, c in enumerate(COLORS)}
SCHEMA = "sapb1_retail"
HISTORY_DAYS = 730
SEASON_WEEKS = {"SS": 26, "FW": 24, "HO": 9}
SEASON_SCALE = 0.5            # styles per season instance = GROUPS count * scale
BASE_BASKETS = 46             # per store-day at traffic 1.0 before day/season factors
COLD_SNAP_DAYS = 21
COMPETITOR_DAYS = 160

DDL = f"""
CREATE SCHEMA {SCHEMA};
COMMENT ON SCHEMA {SCHEMA} IS 'Synthetic SAP Business One-style retail data for Northloom Apparel, a fictional US fashion retailer (KDAPT demo). Money in USD.';

CREATE TABLE {SCHEMA}.oitb (
    itmsgrpcod   integer PRIMARY KEY,
    itmsgrpnam   varchar(40) NOT NULL
);
CREATE TABLE {SCHEMA}.owhs (
    whscode       varchar(8) PRIMARY KEY,
    whsname       varchar(60) NOT NULL,
    u_city        varchar(40) NOT NULL,
    u_state       varchar(2) NOT NULL,
    u_region      varchar(20) NOT NULL,
    u_store_type  varchar(10) NOT NULL,
    u_sqft        integer NOT NULL,
    u_open_date   date NOT NULL
);
CREATE TABLE {SCHEMA}.oslp (
    slpcode     integer PRIMARY KEY,
    slpname     varchar(60) NOT NULL,
    u_whscode   varchar(8) REFERENCES {SCHEMA}.owhs(whscode)
);
CREATE TABLE {SCHEMA}.ocrd (
    cardcode        varchar(15) PRIMARY KEY,
    cardname        varchar(80) NOT NULL,
    cardtype        char(1) NOT NULL,
    u_country       varchar(30),
    u_loyalty_tier  varchar(10),
    u_join_date     date,
    u_home_whs      varchar(8) REFERENCES {SCHEMA}.owhs(whscode),
    u_state         varchar(2)
);
CREATE TABLE {SCHEMA}.oitm (
    itemcode        varchar(30) PRIMARY KEY,
    itemname        varchar(120) NOT NULL,
    itmsgrpcod      integer NOT NULL REFERENCES {SCHEMA}.oitb(itmsgrpcod),
    u_style         varchar(60) NOT NULL,
    u_color         varchar(20) NOT NULL,
    u_size          varchar(5) NOT NULL,
    u_season        varchar(6) NOT NULL,
    u_basic         boolean NOT NULL,
    u_retail_price  numeric(10,2) NOT NULL,
    avgprice        numeric(10,2) NOT NULL,
    cardcode        varchar(15) NOT NULL REFERENCES {SCHEMA}.ocrd(cardcode),
    u_launch_date   date
);
CREATE TABLE {SCHEMA}.oitw (
    itemcode    varchar(30) NOT NULL REFERENCES {SCHEMA}.oitm(itemcode),
    whscode     varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    onhand      integer NOT NULL,
    iscommited  integer NOT NULL,
    onorder     integer NOT NULL,
    PRIMARY KEY (itemcode, whscode)
);
CREATE TABLE {SCHEMA}.kd_promo (
    code           varchar(10) PRIMARY KEY,
    name           varchar(60) NOT NULL,
    promo_type     varchar(15) NOT NULL,
    start_date     date NOT NULL,
    end_date       date NOT NULL,
    discount_pct   numeric(5,2) NOT NULL,
    itmsgrpcod     integer REFERENCES {SCHEMA}.oitb(itmsgrpcod),
    eligibility    varchar(30) NOT NULL
);
CREATE TABLE {SCHEMA}.kd_markdown (
    code             integer PRIMARY KEY,
    u_style          varchar(60) NOT NULL,
    u_season         varchar(6) NOT NULL,
    markdown_date    date NOT NULL,
    markdown_pct     numeric(5,2) NOT NULL,
    reason           varchar(30) NOT NULL
);
CREATE TABLE {SCHEMA}.kd_otb_plan (
    u_season                 varchar(6) NOT NULL,
    itmsgrpcod               integer NOT NULL REFERENCES {SCHEMA}.oitb(itmsgrpcod),
    planned_units            integer NOT NULL,
    planned_sell_thru_pct    numeric(5,1) NOT NULL,
    PRIMARY KEY (u_season, itmsgrpcod)
);
CREATE TABLE {SCHEMA}.oinv (
    docentry    integer PRIMARY KEY,
    docnum      integer NOT NULL,
    docdate     date NOT NULL,
    cardcode    varchar(15) NOT NULL REFERENCES {SCHEMA}.ocrd(cardcode),
    u_channel   varchar(10) NOT NULL,
    u_whscode   varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    slpcode     integer REFERENCES {SCHEMA}.oslp(slpcode),
    doctotal    numeric(12,2) NOT NULL
);
CREATE TABLE {SCHEMA}.inv1 (
    docentry      integer NOT NULL REFERENCES {SCHEMA}.oinv(docentry),
    linenum       integer NOT NULL,
    itemcode      varchar(30) NOT NULL REFERENCES {SCHEMA}.oitm(itemcode),
    quantity      integer NOT NULL,
    pricebefdi    numeric(10,2) NOT NULL,
    discprcnt     numeric(5,2) NOT NULL,
    price         numeric(10,2) NOT NULL,
    linetotal     numeric(12,2) NOT NULL,
    grossbuypr    numeric(10,2) NOT NULL,
    whscode       varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    u_markdown_pct numeric(5,2) NOT NULL,
    u_promo_code  varchar(10) REFERENCES {SCHEMA}.kd_promo(code),
    PRIMARY KEY (docentry, linenum)
);
CREATE TABLE {SCHEMA}.orin (
    docentry         integer PRIMARY KEY,
    docnum           integer NOT NULL,
    docdate          date NOT NULL,
    cardcode         varchar(15) NOT NULL REFERENCES {SCHEMA}.ocrd(cardcode),
    u_channel        varchar(10) NOT NULL,
    u_whscode        varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    doctotal         numeric(12,2) NOT NULL
);
CREATE TABLE {SCHEMA}.rin1 (
    docentry          integer NOT NULL REFERENCES {SCHEMA}.orin(docentry),
    linenum           integer NOT NULL,
    itemcode          varchar(30) NOT NULL REFERENCES {SCHEMA}.oitm(itemcode),
    quantity          integer NOT NULL,
    price             numeric(10,2) NOT NULL,
    linetotal         numeric(12,2) NOT NULL,
    whscode           varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    baseentry         integer NOT NULL REFERENCES {SCHEMA}.oinv(docentry),
    baseline          integer NOT NULL,
    u_return_reason   varchar(20) NOT NULL,
    PRIMARY KEY (docentry, linenum)
);
CREATE TABLE {SCHEMA}.opor (
    docentry     integer PRIMARY KEY,
    docnum       integer NOT NULL,
    docdate      date NOT NULL,
    docduedate   date NOT NULL,
    cardcode     varchar(15) NOT NULL REFERENCES {SCHEMA}.ocrd(cardcode),
    docstatus    char(1) NOT NULL,
    u_season     varchar(6) NOT NULL,
    doctotal     numeric(14,2) NOT NULL
);
CREATE TABLE {SCHEMA}.por1 (
    docentry   integer NOT NULL REFERENCES {SCHEMA}.opor(docentry),
    linenum    integer NOT NULL,
    itemcode   varchar(30) NOT NULL REFERENCES {SCHEMA}.oitm(itemcode),
    quantity   integer NOT NULL,
    openqty    integer NOT NULL,
    price      numeric(10,2) NOT NULL,
    linetotal  numeric(14,2) NOT NULL,
    shipdate   date NOT NULL,
    whscode    varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    PRIMARY KEY (docentry, linenum)
);
CREATE TABLE {SCHEMA}.opdn (
    docentry   integer PRIMARY KEY,
    docnum     integer NOT NULL,
    docdate    date NOT NULL,
    cardcode   varchar(15) NOT NULL REFERENCES {SCHEMA}.ocrd(cardcode),
    doctotal   numeric(14,2) NOT NULL
);
CREATE TABLE {SCHEMA}.pdn1 (
    docentry   integer NOT NULL REFERENCES {SCHEMA}.opdn(docentry),
    linenum    integer NOT NULL,
    itemcode   varchar(30) NOT NULL REFERENCES {SCHEMA}.oitm(itemcode),
    quantity   integer NOT NULL,
    price      numeric(10,2) NOT NULL,
    linetotal  numeric(14,2) NOT NULL,
    whscode    varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    baseentry  integer NOT NULL REFERENCES {SCHEMA}.opor(docentry),
    PRIMARY KEY (docentry, linenum)
);
CREATE TABLE {SCHEMA}.owtr (
    docentry    integer PRIMARY KEY,
    docnum      integer NOT NULL,
    docdate     date NOT NULL,
    filler      varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    towhscode   varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    u_reason    varchar(15) NOT NULL
);
CREATE TABLE {SCHEMA}.wtr1 (
    docentry    integer NOT NULL REFERENCES {SCHEMA}.owtr(docentry),
    linenum     integer NOT NULL,
    itemcode    varchar(30) NOT NULL REFERENCES {SCHEMA}.oitm(itemcode),
    quantity    integer NOT NULL,
    fromwhscod  varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    whscode     varchar(8) NOT NULL REFERENCES {SCHEMA}.owhs(whscode),
    PRIMARY KEY (docentry, linenum)
);
CREATE INDEX ix_ret_oinv_date ON {SCHEMA}.oinv(docdate);
CREATE INDEX ix_ret_inv1_item ON {SCHEMA}.inv1(itemcode);
CREATE INDEX ix_ret_rin1_base ON {SCHEMA}.rin1(baseentry);
"""

COMMENTS = f"""
COMMENT ON TABLE {SCHEMA}.oitb IS 'Item groups (categories): Outerwear, Knitwear, Tops, Dresses, Denim, Pants, Activewear, Accessories.';
COMMENT ON TABLE {SCHEMA}.owhs IS 'Warehouses: the 16 stores (u_store_type Store), the webstore (Online) and the distribution center (DC), with city, state and region.';
COMMENT ON TABLE {SCHEMA}.oslp IS 'Sales employees (store associates).';
COMMENT ON TABLE {SCHEMA}.ocrd IS 'Business partners: cardtype C = customers (loyalty members with u_loyalty_tier; C-WALKIN and C-WEBGUEST are anonymous shoppers), cardtype S = suppliers (vendors).';
COMMENT ON TABLE {SCHEMA}.oitm IS 'Items (SKUs): one row per style + color + size. u_style = style name, u_season = collection (e.g. SS26 spring/summer 2026, FW26 fall/winter, HO26 holiday, CORE = never-out-of-stock basics), u_retail_price = full price, avgprice = unit cost, cardcode = vendor.';
COMMENT ON TABLE {SCHEMA}.oitw IS 'Stock per item per warehouse: onhand (units in stock), iscommited (reserved), onorder (on open purchase orders, DC only).';
COMMENT ON TABLE {SCHEMA}.oinv IS 'A/R invoices = sales transactions: one row per POS basket (store) or web order. u_channel Store/Online, u_whscode = selling store, cardcode = loyalty member or walk-in/web guest, doctotal = basket value.';
COMMENT ON TABLE {SCHEMA}.inv1 IS 'Invoice lines: item, quantity, pricebefdi (price before promo discount, after markdown), discprcnt (promo discount %), price (net unit price), linetotal (net sales), grossbuypr (unit cost). Gross margin = linetotal - quantity * grossbuypr.';
COMMENT ON TABLE {SCHEMA}.orin IS 'A/R credit memos = customer returns (header).';
COMMENT ON TABLE {SCHEMA}.rin1 IS 'Return lines with reason (Fit, Quality, Changed mind, Damaged); baseentry/baseline point to the original invoice line. Return rate = returned units / sold units.';
COMMENT ON TABLE {SCHEMA}.opor IS 'Purchase orders to vendors by collection (u_season). docstatus O = open, C = closed.';
COMMENT ON TABLE {SCHEMA}.por1 IS 'Purchase order lines; openqty = units not yet received.';
COMMENT ON TABLE {SCHEMA}.opdn IS 'Goods receipt POs: deliveries received at the distribution center.';
COMMENT ON TABLE {SCHEMA}.pdn1 IS 'Goods receipt lines. Sell-through % of a style/collection = (units sold - units returned) / units received * 100.';
COMMENT ON TABLE {SCHEMA}.owtr IS 'Inventory transfers between warehouses: Allocation (initial DC to store), Replenishment (DC to store top-ups).';
COMMENT ON TABLE {SCHEMA}.wtr1 IS 'Inventory transfer lines: from warehouse (fromwhscod) to warehouse (whscode).';
COMMENT ON TABLE {SCHEMA}.kd_promo IS 'Promotions (SAP B1 user-defined table @KD_PROMO): dates, discount %, eligible item group and eligibility rule. Invoice lines sold on promotion carry inv1.u_promo_code.';
COMMENT ON TABLE {SCHEMA}.kd_markdown IS 'Permanent markdowns per style (user-defined table @KD_MARKDOWN): date and % off full price.';
COMMENT ON TABLE {SCHEMA}.kd_otb_plan IS 'Open-to-buy plan per collection and item group (user-defined table @KD_OTB_PLAN): planned units and planned sell-through %.';
"""

TABLE_ORDER = ["oitb", "owhs", "oslp", "ocrd", "oitm", "oitw", "kd_promo", "kd_markdown", "kd_otb_plan", "oinv",
               "inv1", "orin", "rin1", "opor", "por1", "opdn", "pdn1", "owtr", "wtr1"]


def first_monday(year: int, month: int) -> dt.date:
    d = dt.date(year, month, 1)
    return d + dt.timedelta(days=(7 - d.weekday()) % 7)


class Generator:
    def __init__(self, as_of: dt.date):
        self.rng = np.random.default_rng(SEED)
        self.as_of = as_of
        self.days = [as_of - dt.timedelta(days=HISTORY_DAYS - i) for i in range(HISTORY_DAYS)]
        self.t = {}

    # ── locations, people ────────────────────────────────────────────────
    def build_locations(self):
        rng = self.rng
        self.locs = STORES + [WEBSTORE]
        whs = [(c, n, city, st, reg, typ, sq, dt.date.fromisoformat(od)) for c, n, city, st, reg, typ, _tr, sq, od
               in self.locs + [DC]]
        self.t["owhs"] = pd.DataFrame(whs, columns=["whscode", "whsname", "u_city", "u_state", "u_region",
                                                    "u_store_type", "u_sqft", "u_open_date"])
        self.loc_codes = [l[0] for l in self.locs]
        self.loc_region = [l[4] for l in self.locs]
        self.loc_traffic = np.array([l[6] for l in self.locs])
        self.regions = sorted(set(self.loc_region))
        slp, code = [], 1
        self.slp_by_loc = {}
        for c in self.loc_codes[:-1]:
            ids = []
            for _ in range(int(rng.integers(4, 7))):
                slp.append((code, f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}", c))
                ids.append(code)
                code += 1
            self.slp_by_loc[c] = ids
        self.t["oslp"] = pd.DataFrame(slp, columns=["slpcode", "slpname", "u_whscode"])

    def build_partners(self):
        rng = self.rng
        rows = [("C-WALKIN", "Walk-in customer", "C", "USA", None, None, None, None),
                ("C-WEBGUEST", "Web guest checkout", "C", "USA", None, None, None, None)]
        n_members = 38000
        home = rng.choice(len(self.locs), size=n_members, p=self.loc_traffic / self.loc_traffic.sum())
        tiers = rng.choice(["Silver", "Gold", "Platinum"], size=n_members, p=[0.62, 0.30, 0.08])
        joins = [self.as_of - dt.timedelta(days=int(d)) for d in rng.integers(30, 2400, n_members)]
        for i in range(n_members):
            loc = self.locs[home[i]]
            rows.append((f"M{100001 + i}", f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}", "C", "USA",
                         str(tiers[i]), joins[i], loc[0], loc[3] if loc[5] == "Store" else str(rng.choice(
                             ["NY", "CA", "WA", "FL", "MA", "TX", "IL", "CO"]))))
        for code, name, country, _groups, _lead in VENDORS:
            rows.append((code, name, "S", country, None, None, None, None))
        self.t["ocrd"] = pd.DataFrame(rows, columns=["cardcode", "cardname", "cardtype", "u_country",
                                                     "u_loyalty_tier", "u_join_date", "u_home_whs", "u_state"])
        self.member_home = home
        self.n_members = n_members

    # ── assortment ───────────────────────────────────────────────────────
    def build_assortment(self):
        rng = self.rng
        start, end = self.days[0], self.as_of
        seasons = []
        for year in range(start.year - 1, end.year + 2):
            for kind, month in (("SS", 2), ("FW", 8), ("HO", 11)):
                launch = first_monday(year, month)
                stop = launch + dt.timedelta(weeks=SEASON_WEEKS[kind] + 20)
                if stop >= start and launch <= end + dt.timedelta(days=120):
                    seasons.append((f"{kind}{str(year)[2:]}", kind, launch))
        self.seasons = seasons
        self.t["oitb"] = pd.DataFrame([(g[0], g[1]) for g in GROUPS], columns=["itmsgrpcod", "itmsgrpnam"])
        vendors_by_group = {}
        for code, _n, _c, groups, lead in VENDORS:
            for g in groups:
                vendors_by_group.setdefault(g, []).append((code, lead))
        styles, used = [], set()

        def name_for(group_name, forced=None):
            if forced and forced not in used:
                used.add(forced)
                return forced
            adj, noun = STYLE_WORDS[group_name]
            for _ in range(200):
                n = f"{rng.choice(adj)} {rng.choice(noun)}"
                if n not in used:
                    used.add(n)
                    return n
            raise RuntimeError("ran out of style names")

        for gcode, gname, size_run, (plo, phi), cost_ratio, counts in GROUPS:
            instances = [("CORE", "CORE", None)] + [s for s in seasons]
            for scode, kind, launch in instances:
                n = counts[kind] if kind == "CORE" else int(round(counts[kind] * SEASON_SCALE))
                if launch and launch > end + dt.timedelta(days=30):
                    n = max(1, n // 2) if n else 0  # next season: a few styles already on order
                for k in range(n):
                    forced = None
                    if scode.startswith("SS") and gname == "Dresses" and k == 0 and scode == f"SS{str(end.year)[2:]}":
                        forced = RETURN_PROBLEM_STYLE
                    if scode == f"FW{str(end.year)[2:]}" and gname == "Knitwear" and k == 0:
                        forced = TRANSFER_STYLE
                    vend, lead = vendors_by_group[gcode][int(rng.integers(0, len(vendors_by_group[gcode])))]
                    price = float(np.round(rng.uniform(plo, phi) / 5) * 5 - 0.01) if phi > 30 else 19.99
                    styles.append(dict(
                        style=name_for(gname, forced), group=gcode, gname=gname, season=scode, kind=kind,
                        launch=launch, price=price, cost=round(price * cost_ratio * rng.uniform(0.92, 1.08), 2),
                        vendor=vend, lead=lead, pop=float(rng.lognormal(0, 0.55)) * (1.6 if kind == "CORE" else 1),
                        basic=gname == "Tops" and kind == "CORE" and k < 8, size_run=size_run))
        self.styles = styles
        skus = []
        for si, s in enumerate(styles):
            sizes, shares = SIZE_RUNS[s["size_run"]]
            n_col = 1 if s["gname"] == "Accessories" and rng.random() < 0.5 else int(rng.integers(1, 4))
            cols = rng.choice(COLORS, size=n_col, replace=False)
            col_share = rng.dirichlet(np.ones(n_col) * 3)
            for ci, col in enumerate(cols):
                for size, share in zip(sizes, shares):
                    code = f"{s['group']}-{si:04d}-{COLOR_CODES[str(col)]}-{size}"
                    skus.append(dict(itemcode=code, style_idx=si, color=str(col), size=size,
                                     weight=s["pop"] * col_share[ci] * share))
        self.skus = pd.DataFrame(skus)
        self.n_sku = len(self.skus)
        st = self.skus.style_idx.values
        self.sku_group = np.array([styles[i]["group"] for i in st])
        self.sku_kind = np.array([styles[i]["kind"] for i in st])
        self.sku_price = np.array([styles[i]["price"] for i in st])
        self.sku_cost = np.array([styles[i]["cost"] for i in st])
        self.sku_basic = np.array([styles[i]["basic"] for i in st])
        self.sku_season = np.array([styles[i]["season"] for i in st])
        self.sku_launch = np.array([styles[i]["launch"] or self.days[0] for i in st])
        group_volume = {101: 0.7, 102: 0.9, 103: 2.2, 104: 1.0, 105: 1.0, 106: 0.9, 107: 1.1, 108: 1.2}
        self.sku_base = self.skus.weight.values * np.array([group_volume[g] for g in self.sku_group])

    def availability(self, d: dt.date) -> tuple[np.ndarray, np.ndarray]:
        """Demand multiplier and markdown % per SKU on day d (seasonal life cycle)."""
        woy = d.isocalendar()[1]
        mult = np.zeros(self.n_sku)
        md = np.zeros(self.n_sku)
        core = self.sku_kind == "CORE"
        core_profile = {101: "winter_mild", 102: "winter_mild", 103: "apparel_core", 104: "apparel_core",
                        105: "apparel_core", 106: "apparel_core", 107: "apparel_core", 108: "general_q4"}
        for g, prof in core_profile.items():
            m = core & (self.sku_group == g)
            mult[m] = season_curve(prof, np.array([woy]))[0]
        for scode, kind, launch in self.seasons:
            m = self.sku_season == scode
            if not m.any():
                continue
            weeks = (d - launch).days / 7
            L = SEASON_WEEKS[kind]
            if weeks < 0:
                continue
            if weeks < 2:
                v, p = 0.5 + 0.25 * weeks, 0.0
            elif weeks < 0.55 * L:
                v, p = 1.0, 0.0
            elif weeks < 0.8 * L:
                v, p = 0.75, 0.30
            elif weeks < L:
                v, p = 0.55, 0.50
            elif weeks < L + 20:
                v, p = 0.18 * (1 - (weeks - L) / 22), 0.60
            else:
                v, p = 0.0, 0.60
            mult[m] = v * (1 + 0.9 * p)
            md[m] = p
        return mult, md

    # ── demand: baskets and lines ────────────────────────────────────────
    def build_demand(self):
        rng = self.rng
        promo_rows = []
        self.promos = []
        for code, name, ptype, off, length, disc, grp, elig, uplift in PROMOS:
            s = self.as_of + dt.timedelta(days=off)
            e = s + dt.timedelta(days=length - 1)
            if e < self.days[0]:
                continue
            self.promos.append(dict(code=code, start=s, end=e, disc=disc / 100, group=grp, elig=elig, uplift=uplift))
            promo_rows.append((code, name, ptype, s, e, float(disc), grp, elig or ("Item group" if grp else "Sitewide")))
        self.t["kd_promo"] = pd.DataFrame(promo_rows, columns=["code", "name", "promo_type", "start_date", "end_date",
                                                               "discount_pct", "itmsgrpcod", "eligibility"])
        self.t["kd_promo"]["itmsgrpcod"] = self.t["kd_promo"]["itmsgrpcod"].astype("Int64")
        warm = {"South": 0.55, "Southwest": 0.5, "Mountain": 1.15, "Midwest": 1.2, "Online": 0.95}
        competitor_start = self.as_of - dt.timedelta(days=COMPETITOR_DAYS)
        cold_start = self.as_of - dt.timedelta(days=COLD_SNAP_DAYS)
        out = {k: [] for k in ("day", "loc", "basket", "sku", "qty", "md", "promo", "disc", "card")}
        basket_id = 0
        is_knit = self.sku_group == 102
        is_outer = self.sku_group == 101
        is_ss = np.char.startswith(self.sku_season.astype(str), "SS")
        for ti, d in enumerate(self.days):
            avail, md = self.availability(d)
            base = self.sku_base * avail
            promo_code = np.full(self.n_sku, None, dtype=object)
            promo_disc = np.zeros(self.n_sku)
            factor = np.ones(self.n_sku)
            for p in self.promos:
                if not (p["start"] <= d <= p["end"]):
                    continue
                elig = np.ones(self.n_sku, dtype=bool)
                if p["group"]:
                    elig &= self.sku_group == p["group"]
                if p["elig"] == "basic":
                    factor[(self.sku_group == 103) & ~self.sku_basic] *= 0.78   # cannibalized full-price tops
                    elig &= self.sku_basic
                elif p["elig"] == "SS":
                    elig &= is_ss
                elif p["elig"] == "markdown":
                    elig &= md > 0
                factor[elig] *= p["uplift"]
                promo_code[elig] = p["code"]
                promo_disc[elig] = p["disc"]
            region_w = {}
            for reg in self.regions:
                w = base * factor
                climate = np.where(is_knit | is_outer, warm[reg], np.where(is_ss, 2 - warm[reg] * 0.85, 1.0))
                w = w * climate
                if reg in COLD_REGIONS and d >= cold_start:
                    w = w * np.where(is_knit, 1.9, np.where(is_outer, 1.45, 1.0))
                s = w.sum()
                region_w[reg] = w / s if s > 0 else None
            day_f = retail_day_factor(d)
            for li, loc in enumerate(self.loc_codes):
                p = region_w[self.loc_region[li]]
                if p is None or day_f == 0:
                    continue
                trend = 1 + (0.12 if loc == "WEB01" else 0.03) * (ti - HISTORY_DAYS) / 365
                comp = 1.0
                if loc == COMPETITOR_STORE and d >= competitor_start:
                    comp = 1 - 0.28 * min(1.0, (d - competitor_start).days / 21)
                mu = BASE_BASKETS * self.loc_traffic[li] * day_f * trend * comp * (0.65 + 0.35 * p.max() / p.max())
                n_b = rng.poisson(mu)
                if n_b == 0:
                    continue
                loyal = rng.random(n_b) < (0.65 if loc == "WEB01" else 0.42)
                sizes = 1 + rng.poisson(np.where(loyal, 1.9, 0.45))
                n_l = int(sizes.sum())
                sku = rng.choice(self.n_sku, size=n_l, p=p)
                b_ids = np.repeat(np.arange(basket_id, basket_id + n_b), sizes)
                cards = np.where(loyal, rng.integers(0, self.n_members, n_b), -1)
                out["day"].append(np.full(n_l, ti, dtype=np.int32))
                out["loc"].append(np.full(n_l, li, dtype=np.int16))
                out["basket"].append(b_ids)
                out["sku"].append(sku)
                out["qty"].append(np.where((self.sku_group[sku] == 108) & (rng.random(n_l) < 0.15), 2, 1))
                out["md"].append(md[sku])
                out["promo"].append(promo_code[sku])
                out["disc"].append(promo_disc[sku])
                out["card"].append(np.repeat(cards, sizes))
                basket_id += n_b
        self.lines = pd.DataFrame({k: np.concatenate(v) for k, v in out.items()})
        self.n_baskets = basket_id

    # ── buys, caps, returns ──────────────────────────────────────────────
    def apply_buys(self):
        rng = self.rng
        L = self.lines
        demand = L.groupby("sku").qty.sum().reindex(range(self.n_sku), fill_value=0).values.astype(float)
        cur_ss = f"SS{str(self.as_of.year)[2:]}"
        cur_fw = f"FW{str(self.as_of.year)[2:]}"
        style_st = {i: rng.uniform(0.74, 0.9) for i in range(len(self.styles))}
        buy = np.zeros(self.n_sku, dtype=int)
        st_idx = self.skus.style_idx.values
        for i, s in enumerate(self.styles):
            m = st_idx == i
            if s["kind"] == "CORE":
                buy[m] = 0  # replenished continuously; computed in build_supply
                continue
            target = style_st[i]
            if (s["gname"], s["kind"]) == OVERBOUGHT and s["season"] == cur_ss:
                target = 0.36
            if s["style"] == TRANSFER_STYLE:
                target = 1.0  # bought to chain demand, then split evenly across stores
            if s["gname"] == "Denim" and s["season"] == cur_fw:
                total = demand[m].sum() / 0.88
                buy[m] = int(np.ceil(total / m.sum()))  # flat across sizes: the planted mistake
                continue
            buy[m] = np.ceil(demand[m] / target + rng.integers(1, 4, m.sum())).astype(int)
        self.buy = buy
        # cap sales by what was bought (chronological): lost sales once sold out
        seasonal = self.sku_kind[L.sku.values] != "CORE"
        L = L.sort_values(["day", "basket"]).reset_index(drop=True)
        cum = L.groupby("sku").qty.cumsum().values
        keep = ~((self.sku_kind[L.sku.values] != "CORE") & (cum > buy[L.sku.values]))
        # SKUs that sold out: any returned unit is resold at once, so returns
        # of these do not come back into stock (see build_sales_docs)
        reached = (self.sku_kind[L.sku.values] != "CORE") & (cum >= buy[L.sku.values])
        self.soldout_skus = set(L.sku.values[reached])
        self.soldout_sku_loc = set()
        # transfer-style SKUs: allocated evenly per store, capped per store
        self.transfer_skus = set(np.where([self.styles[i]["style"] == TRANSFER_STYLE for i in st_idx])[0])
        self.store_alloc = {}
        if self.transfer_skus:
            n_store = len(self.loc_codes)
            for k in self.transfer_skus:
                per = int(np.floor(buy[k] / n_store))
                self.store_alloc[k] = per
            m = L.sku.isin(list(self.transfer_skus)).values & keep
            sub = L[m]
            cum_loc = sub.groupby(["sku", "loc"]).qty.cumsum().values
            cap = np.array([self.store_alloc[k] for k in sub.sku.values])
            drop_idx = sub.index[cum_loc > cap]
            keep[drop_idx] = False
            self.soldout_sku_loc = set(zip(sub.sku.values[cum_loc >= cap], sub["loc"].values[cum_loc >= cap]))
        self.lost_sales = int(L.qty[~keep].sum())
        self.lines = L[keep].reset_index(drop=True)

    def build_sales_docs(self):
        rng = self.rng
        L = self.lines
        # renumber baskets densely (some lost all their lines)
        codes, uniq = pd.factorize(L.basket, sort=True)
        L["docentry"] = codes + 1
        L["linenum"] = L.groupby("docentry").cumcount()
        price_list = self.sku_price[L.sku.values]
        pricebefdi = np.round(price_list * (1 - L.md.values), 2)
        price = np.round(pricebefdi * (1 - L.disc.values), 2)
        L["pricebefdi"], L["price"] = pricebefdi, price
        L["linetotal"] = np.round(price * L.qty.values, 2)
        whs = np.array(self.loc_codes)[L["loc"].values]
        member_codes = np.array([f"M{100001 + i}" for i in range(self.n_members)])
        card = np.where(L.card.values >= 0, member_codes[np.maximum(L.card.values, 0)],
                        np.where(whs == "WEB01", "C-WEBGUEST", "C-WALKIN"))
        L["whscode"], L["cardcode"] = whs, card
        self.t["inv1"] = pd.DataFrame({
            "docentry": L.docentry, "linenum": L.linenum, "itemcode": self.skus.itemcode.values[L.sku.values],
            "quantity": L.qty, "pricebefdi": pricebefdi, "discprcnt": np.round(L.disc.values * 100, 2),
            "price": price, "linetotal": L.linetotal, "grossbuypr": self.sku_cost[L.sku.values], "whscode": whs,
            "u_markdown_pct": np.round(L.md.values * 100, 2), "u_promo_code": L.promo.values})
        hdr = L.groupby("docentry").agg(day=("day", "first"), cardcode=("cardcode", "first"),
                                        whscode=("whscode", "first"), doctotal=("linetotal", "sum"))
        days = np.array(self.days)
        slp = [(int(rng.choice(self.slp_by_loc[w])) if w != "WEB01" else None) for w in hdr.whscode.values]
        self.t["oinv"] = pd.DataFrame({
            "docentry": hdr.index.values, "docnum": hdr.index.values + 1_000_000, "docdate": days[hdr.day.values],
            "cardcode": hdr.cardcode.values, "u_channel": np.where(hdr.whscode.values == "WEB01", "Online", "Store"),
            "u_whscode": hdr.whscode.values, "slpcode": pd.array(slp, dtype="Int64"),
            "doctotal": np.round(hdr.doctotal.values, 2)})

        # returns from actual lines
        online = L.whscode.values == "WEB01"
        grp = self.sku_group[L.sku.values]
        p_ret = np.where(online, 0.16, 0.05)
        p_ret = np.where(grp == 104, np.where(online, 0.22, 0.075), p_ret)
        p_ret = np.where(grp == 108, p_ret * 0.4, p_ret)
        problem = np.array([self.styles[i]["style"] == RETURN_PROBLEM_STYLE for i in self.skus.style_idx.values])
        is_problem = problem[L.sku.values]
        p_ret = np.where(is_problem, np.where(online, 0.31, 0.08), p_ret)
        ret_day = L.day.values + rng.integers(2, 31, len(L))
        soldout = L.sku.isin(list(self.soldout_skus)).values | np.array(
            [(k, l) in self.soldout_sku_loc for k, l in zip(L.sku.values, L["loc"].values)])             if self.soldout_sku_loc else L.sku.isin(list(self.soldout_skus)).values
        r = (rng.random(len(L)) < p_ret) & (ret_day < len(self.days)) & ~soldout
        R = L[r].copy()
        R["ret_day"] = ret_day[r]
        reasons = np.where(is_problem[r], np.where(rng.random(r.sum()) < 0.8, "Fit", "Quality"),
                           rng.choice(["Fit", "Changed mind", "Quality", "Damaged"], size=r.sum(), p=[0.45, 0.35, 0.14, 0.06]))
        R["reason"] = reasons
        rcodes, _ = pd.factorize(R.docentry, sort=True)
        R["r_doc"] = rcodes + 1
        R["r_line"] = R.groupby("r_doc").cumcount()
        self.t["rin1"] = pd.DataFrame({
            "docentry": R.r_doc, "linenum": R.r_line, "itemcode": self.skus.itemcode.values[R.sku.values],
            "quantity": R.qty, "price": R.price, "linetotal": R.linetotal, "whscode": R.whscode,
            "baseentry": R.docentry, "baseline": R.linenum, "u_return_reason": R.reason})
        rh = R.groupby("r_doc").agg(day=("ret_day", "max"), cardcode=("cardcode", "first"),
                                    whscode=("whscode", "first"), doctotal=("linetotal", "sum"))
        self.t["orin"] = pd.DataFrame({
            "docentry": rh.index.values, "docnum": rh.index.values + 5_000_000, "docdate": days[rh.day.values],
            "cardcode": rh.cardcode.values, "u_channel": np.where(rh.whscode.values == "WEB01", "Online", "Store"),
            "u_whscode": rh.whscode.values, "doctotal": np.round(rh.doctotal.values, 2)})
        self.returns = R

    # ── supply: purchases, receipts, transfers, stock ────────────────────
    def build_supply(self):
        rng = self.rng
        L, R = self.lines, self.returns
        n_loc = len(self.loc_codes)
        sold = np.zeros((self.n_sku, n_loc), dtype=int)
        np.add.at(sold, (L.sku.values, L["loc"].values), L.qty.values)
        ret = np.zeros((self.n_sku, n_loc), dtype=int)
        np.add.at(ret, (R.sku.values, R["loc"].values), R.qty.values)
        net = sold - ret
        st_idx = self.skus.style_idx.values
        receipts = np.array(self.buy, dtype=int)
        core = self.sku_kind == "CORE"
        receipts[core] = np.ceil(net[core].sum(axis=1) * 1.0 + rng.integers(15, 60, core.sum())).astype(int)
        alloc = np.zeros((self.n_sku, n_loc), dtype=int)
        repl = np.zeros((self.n_sku, n_loc), dtype=int)
        share = net / np.maximum(net.sum(axis=1, keepdims=True), 1)
        for k in range(self.n_sku):
            if k in self.transfer_skus:
                alloc[k, :] = self.store_alloc[k]
                continue
            if core[k]:
                alloc[k] = np.maximum(net[k] + rng.integers(2, 9, n_loc), 0)
                continue
            if net[k].sum() == 0 and receipts[k] > 0:
                alloc[k] = np.floor(receipts[k] * 0.6 * self.loc_traffic / self.loc_traffic.sum()).astype(int)
                continue
            alloc[k] = np.floor(receipts[k] * 0.62 * share[k]).astype(int)
            need = np.maximum(net[k] - alloc[k], 0)
            avail = receipts[k] - alloc[k].sum()
            if need.sum() > avail:
                need = np.floor(need * avail / need.sum()).astype(int)
                short = net[k] - alloc[k] - need
                need += np.minimum(np.maximum(short, 0), 0)
            repl[k] = need
        onhand_loc = alloc + repl - net
        # rounding can leave a store at -1/-2: top it up from the DC
        fix = np.maximum(-onhand_loc, 0)
        repl += fix
        onhand_loc += fix
        receipts = np.maximum(receipts, (alloc + repl).sum(axis=1))
        dc_onhand = receipts - (alloc + repl).sum(axis=1)

        # purchase orders + receipts per (season, vendor); core monthly
        po_rows, por1, pdn_rows, pdn1 = [], [], [], []
        po_id = pdn_id = 0
        onorder = np.zeros(self.n_sku, dtype=int)
        by_key = {}
        for k in range(self.n_sku):
            s = self.styles[st_idx[k]]
            if receipts[k] <= 0 and not (s["launch"] and s["launch"] > self.as_of):
                continue
            if s["kind"] == "CORE":
                months = 6  # bi-monthly replenishment POs over two years
                parts = rng.multinomial(int(receipts[k]), np.ones(months) / months)
                for mi, q in enumerate(parts):
                    due = self.days[0] + dt.timedelta(days=int(60 + mi * 121))
                    by_key.setdefault(("CORE", s["vendor"], due), []).append((k, int(q)))
            else:
                qty = int(receipts[k]) if s["launch"] <= self.as_of else int(np.ceil(self.sku_base[k] * 900))
                by_key.setdefault((s["season"], s["vendor"], s["launch"] - dt.timedelta(days=12)), []).append((k, qty))
        for (season, vend, due), items in sorted(by_key.items(), key=lambda x: x[0][2]):
            lead = next(v[4] for v in VENDORS if v[0] == vend)
            po_id += 1
            order_date = due - dt.timedelta(days=lead)
            received = due + dt.timedelta(days=int(rng.integers(-3, 8)))
            is_open = received > self.as_of
            total = 0.0
            for ln, (k, q) in enumerate(items):
                price = float(self.sku_cost[k])
                por1.append((po_id, ln, self.skus.itemcode.iat[k], q, q if is_open else 0, price, round(price * q, 2),
                             due, "DC01"))
                total += price * q
                if is_open:
                    onorder[k] += q
            po_rows.append((po_id, 4_000_000 + po_id, order_date, due, vend, "O" if is_open else "C", season,
                            round(total, 2)))
            if not is_open:
                pdn_id += 1
                for ln, (k, q) in enumerate(items):
                    price = float(self.sku_cost[k])
                    pdn1.append((pdn_id, ln, self.skus.itemcode.iat[k], q, price, round(price * q, 2), "DC01", po_id))
                pdn_rows.append((pdn_id, 6_000_000 + pdn_id, received, vend, round(total, 2)))
        self.t["opor"] = pd.DataFrame(po_rows, columns=["docentry", "docnum", "docdate", "docduedate", "cardcode",
                                                        "docstatus", "u_season", "doctotal"])
        self.t["por1"] = pd.DataFrame(por1, columns=["docentry", "linenum", "itemcode", "quantity", "openqty", "price",
                                                     "linetotal", "shipdate", "whscode"])
        self.t["opdn"] = pd.DataFrame(pdn_rows, columns=["docentry", "docnum", "docdate", "cardcode", "doctotal"])
        self.t["pdn1"] = pd.DataFrame(pdn1, columns=["docentry", "linenum", "itemcode", "quantity", "price",
                                                     "linetotal", "whscode", "baseentry"])

        # transfers: allocation before launch, replenishment mid-season
        tr_hdr, tr_lines = {}, []

        def transfer(date, to_loc, reason, k, q):
            key = (date, to_loc, reason)
            if key not in tr_hdr:
                tr_hdr[key] = len(tr_hdr) + 1
            tr_lines.append((tr_hdr[key], k, int(q), to_loc))

        for k in range(self.n_sku):
            s = self.styles[st_idx[k]]
            launch = s["launch"] or self.days[0]
            a_date = max(self.days[0], launch - dt.timedelta(days=5))
            r_date = min(self.as_of - dt.timedelta(days=1),
                         launch + dt.timedelta(weeks=(SEASON_WEEKS.get(s["kind"], 26)) // 2)) if s["launch"] else \
                self.days[0] + dt.timedelta(days=int(rng.integers(90, 600)))
            for li in range(n_loc):
                if alloc[k, li] > 0:
                    transfer(a_date, li, "Allocation", k, alloc[k, li])
                if repl[k, li] > 0:
                    transfer(max(a_date + dt.timedelta(days=7), r_date), li, "Replenishment", k, repl[k, li])
        hdr_rows = [(doc, 7_000_000 + doc, date, "DC01", self.loc_codes[to], reason)
                    for (date, to, reason), doc in tr_hdr.items()]
        self.t["owtr"] = pd.DataFrame(hdr_rows, columns=["docentry", "docnum", "docdate", "filler", "towhscode",
                                                         "u_reason"])
        tl = pd.DataFrame(tr_lines, columns=["docentry", "k", "quantity", "to"])
        tl["linenum"] = tl.groupby("docentry").cumcount()
        self.t["wtr1"] = pd.DataFrame({
            "docentry": tl.docentry, "linenum": tl.linenum, "itemcode": self.skus.itemcode.values[tl.k.values],
            "quantity": tl.quantity, "fromwhscod": "DC01", "whscode": np.array(self.loc_codes)[tl["to"].values]})

        rows = []
        codes = self.skus.itemcode.values
        for k in range(self.n_sku):
            for li, loc in enumerate(self.loc_codes):
                if alloc[k, li] or repl[k, li] or sold[k, li]:
                    oh = int(onhand_loc[k, li])
                    rows.append((codes[k], loc, oh, int(rng.integers(0, 2)) if loc == "WEB01" and oh else 0, 0))
            rows.append((codes[k], "DC01", int(dc_onhand[k]), 0, int(onorder[k])))
        self.t["oitw"] = pd.DataFrame(rows, columns=["itemcode", "whscode", "onhand", "iscommited", "onorder"])
        self.receipts = receipts

    def build_masters_out(self):
        rng = self.rng
        st = self.skus.style_idx.values
        self.t["oitm"] = pd.DataFrame({
            "itemcode": self.skus.itemcode,
            "itemname": [f"{self.styles[i]['style']} - {c} - {s}" for i, c, s in zip(st, self.skus.color, self.skus["size"])],
            "itmsgrpcod": self.sku_group, "u_style": [self.styles[i]["style"] for i in st],
            "u_color": self.skus.color, "u_size": self.skus["size"], "u_season": self.sku_season,
            "u_basic": self.sku_basic, "u_retail_price": self.sku_price, "avgprice": self.sku_cost,
            "cardcode": [self.styles[i]["vendor"] for i in st],
            "u_launch_date": [self.styles[i]["launch"] for i in st]})
        md_rows, code = [], 1
        for s in self.styles:
            if s["kind"] == "CORE" or s["launch"] is None or s["launch"] > self.as_of:
                continue
            L = SEASON_WEEKS[s["kind"]]
            for frac, pct, reason in ((0.55, 30, "Seasonal markdown"), (0.8, 50, "Seasonal markdown"),
                                      (1.0, 60, "Clearance")):
                d = s["launch"] + dt.timedelta(weeks=int(np.ceil(L * frac)))
                if d <= self.as_of:
                    md_rows.append((code, s["style"], s["season"], d, float(pct), reason))
                    code += 1
        self.t["kd_markdown"] = pd.DataFrame(md_rows, columns=["code", "u_style", "u_season", "markdown_date",
                                                               "markdown_pct", "reason"])
        # open-to-buy plan: planned units = what a ~70% sell-through plan expected
        pl = []
        net = self.lines.groupby("sku").qty.sum().reindex(range(self.n_sku), fill_value=0).values
        for scode, kind, launch in self.seasons:
            for g in GROUPS:
                m = (self.sku_season == scode) & (self.sku_group == g[0])
                if not m.any():
                    continue
                planned = int(max(net[m].sum() / 0.70, self.receipts[m].sum() * 0.7))
                pl.append((scode, g[0], planned, 70.0))
        self.t["kd_otb_plan"] = pd.DataFrame(pl, columns=["u_season", "itmsgrpcod", "planned_units",
                                                          "planned_sell_thru_pct"])

    def build(self) -> dict:
        for s in [self.build_locations, self.build_partners, self.build_assortment, self.build_demand,
                  self.apply_buys, self.build_sales_docs, self.build_supply, self.build_masters_out]:
            t0 = time.time()
            s()
            print(f"  {s.__name__:<20} {time.time() - t0:5.1f}s")
        print(f"  baskets {len(self.t['oinv']):,}  lines {len(self.t['inv1']):,}  lost sales units {self.lost_sales:,}")
        return self.t


# ─────────────────────────────────────────────────────────────────────────────
STORY_CHECKS = [
    ("Spring outerwear (SS current) sell-through % vs other SS current groups",
     f"""WITH rec AS (SELECT i.itemcode, i.itmsgrpcod, i.u_season, SUM(d.quantity) AS received
                     FROM {SCHEMA}.pdn1 d JOIN {SCHEMA}.oitm i USING (itemcode) GROUP BY 1, 2, 3),
             sold AS (SELECT itemcode, SUM(quantity) AS sold FROM {SCHEMA}.inv1 GROUP BY 1),
             ret AS (SELECT itemcode, SUM(quantity) AS returned FROM {SCHEMA}.rin1 GROUP BY 1)
        SELECT ROUND(100.0 * SUM(COALESCE(sold, 0) - COALESCE(returned, 0)) FILTER (WHERE itmsgrpcod = 101) / NULLIF(SUM(received) FILTER (WHERE itmsgrpcod = 101), 0), 1),
               ROUND(100.0 * SUM(COALESCE(sold, 0) - COALESCE(returned, 0)) FILTER (WHERE itmsgrpcod <> 101) / NULLIF(SUM(received) FILTER (WHERE itmsgrpcod <> 101), 0), 1)
        FROM rec LEFT JOIN sold USING (itemcode) LEFT JOIN ret USING (itemcode) WHERE u_season = %(ss)s""",
     lambda r: r[0] <= 48 and r[1] >= 65),
    ("FW denim on hand: sizes 32/34 vs 28/38/40",
     f"""SELECT SUM(w.onhand) FILTER (WHERE i.u_size IN ('32', '34')), SUM(w.onhand) FILTER (WHERE i.u_size IN ('28', '38', '40'))
        FROM {SCHEMA}.oitw w JOIN {SCHEMA}.oitm i USING (itemcode) WHERE i.itmsgrpcod = 105 AND i.u_season = %(fw)s""",
     lambda r: r[0] <= 0.1 * r[1]),
    ("Austin sales last 13 weeks vs same weeks last year (%), chain excl. Austin (%)",
     f"""SELECT ROUND(100 * (SUM(doctotal) FILTER (WHERE u_whscode = 'ATX01' AND docdate >= %(d91)s) / NULLIF(SUM(doctotal) FILTER (WHERE u_whscode = 'ATX01' AND docdate >= %(ly91)s AND docdate < %(ly)s), 0) - 1), 1),
               ROUND(100 * (SUM(doctotal) FILTER (WHERE u_whscode NOT IN ('ATX01', 'WEB01') AND docdate >= %(d91)s) / NULLIF(SUM(doctotal) FILTER (WHERE u_whscode NOT IN ('ATX01', 'WEB01') AND docdate >= %(ly91)s AND docdate < %(ly)s), 0) - 1), 1)
        FROM {SCHEMA}.oinv""",
     lambda r: r[0] <= -15 and r[1] >= -5),
    ("Marlow Wrap Dress return rate %: online vs stores",
     f"""SELECT ROUND(100.0 * SUM(r.qty) FILTER (WHERE s.whscode = 'WEB01') / NULLIF(SUM(s.quantity) FILTER (WHERE s.whscode = 'WEB01'), 0), 1),
               ROUND(100.0 * SUM(r.qty) FILTER (WHERE s.whscode <> 'WEB01') / NULLIF(SUM(s.quantity) FILTER (WHERE s.whscode <> 'WEB01'), 0), 1)
        FROM {SCHEMA}.inv1 s JOIN {SCHEMA}.oitm i USING (itemcode)
        LEFT JOIN (SELECT baseentry, baseline, SUM(quantity) AS qty FROM {SCHEMA}.rin1 GROUP BY 1, 2) r
               ON r.baseentry = s.docentry AND r.baseline = s.linenum
        WHERE i.u_style = 'Marlow Wrap Dress'""",
     lambda r: r[0] >= 24 and r[1] <= 12),
    ("BOGO: basic tee units during promo vs 3 weeks before (x), other tops (x)",
     f"""SELECT ROUND(1.0 * SUM(l.quantity) FILTER (WHERE i.u_basic AND h.docdate BETWEEN p.start_date AND p.end_date) / NULLIF(SUM(l.quantity) FILTER (WHERE i.u_basic AND h.docdate BETWEEN p.start_date - 21 AND p.start_date - 1), 0), 2),
               ROUND(1.0 * SUM(l.quantity) FILTER (WHERE NOT i.u_basic AND h.docdate BETWEEN p.start_date AND p.end_date) / NULLIF(SUM(l.quantity) FILTER (WHERE NOT i.u_basic AND h.docdate BETWEEN p.start_date - 21 AND p.start_date - 1), 0), 2)
        FROM {SCHEMA}.inv1 l JOIN {SCHEMA}.oinv h USING (docentry) JOIN {SCHEMA}.oitm i USING (itemcode)
        CROSS JOIN (SELECT start_date, end_date FROM {SCHEMA}.kd_promo WHERE code = %(bogo)s) p
        WHERE i.itmsgrpcod = 103 AND i.u_season = 'CORE'""",
     lambda r: r[0] >= 1.5 and r[1] <= 0.95),
    ("Avg basket value: loyalty members vs anonymous (USD)",
     f"""SELECT ROUND(AVG(doctotal) FILTER (WHERE cardcode LIKE 'M%%'), 2), ROUND(AVG(doctotal) FILTER (WHERE cardcode NOT LIKE 'M%%'), 2)
        FROM {SCHEMA}.oinv""",
     lambda r: r[0] >= 1.8 * r[1]),
    ("Knitwear units last 3 weeks vs prior 3 weeks: cold regions (x), warm regions (x)",
     f"""SELECT ROUND(1.0 * SUM(l.quantity) FILTER (WHERE w.u_region IN ('Mountain', 'Midwest') AND h.docdate >= %(d21)s) / NULLIF(SUM(l.quantity) FILTER (WHERE w.u_region IN ('Mountain', 'Midwest') AND h.docdate >= %(d42)s AND h.docdate < %(d21)s), 0), 2),
               ROUND(1.0 * SUM(l.quantity) FILTER (WHERE w.u_region IN ('South', 'Southwest') AND h.docdate >= %(d21)s) / NULLIF(SUM(l.quantity) FILTER (WHERE w.u_region IN ('South', 'Southwest') AND h.docdate >= %(d42)s AND h.docdate < %(d21)s), 0), 2)
        FROM {SCHEMA}.inv1 l JOIN {SCHEMA}.oinv h USING (docentry) JOIN {SCHEMA}.oitm i USING (itemcode)
        JOIN {SCHEMA}.owhs w ON w.whscode = h.u_whscode WHERE i.itmsgrpcod = 102""",
     lambda r: r[0] >= r[1] * 1.3),
    ("Alpine Cable Crewneck on hand: cold-region stores vs warm-region stores",
     f"""SELECT SUM(o.onhand) FILTER (WHERE w.u_region IN ('Mountain', 'Midwest')), SUM(o.onhand) FILTER (WHERE w.u_region IN ('South', 'Southwest'))
        FROM {SCHEMA}.oitw o JOIN {SCHEMA}.oitm i USING (itemcode) JOIN {SCHEMA}.owhs w USING (whscode)
        WHERE i.u_style = 'Alpine Cable Crewneck'""",
     lambda r: r[0] <= 0.15 * r[1] and r[1] > 0),
]


def check_stories(cur, as_of: dt.date) -> None:
    yy = str(as_of.year)[2:]
    params = {"ss": f"SS{yy}", "fw": f"FW{yy}", "bogo": BOGO_PROMO,
              "d21": as_of - dt.timedelta(days=21), "d42": as_of - dt.timedelta(days=42),
              "d91": as_of - dt.timedelta(days=91), "ly": as_of - dt.timedelta(days=364),
              "ly91": as_of - dt.timedelta(days=455)}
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
    print(f"Generating retail data as of {as_of} (seed {SEED}) ...")
    tables = Generator(as_of).build()
    with generator_transaction([SCHEMA], reset) as cur:
        cur.execute(DDL)
        cur.execute(COMMENTS)
        counts = {}
        for name in TABLE_ORDER:
            t0 = time.time()
            counts[name] = load_tables(cur, SCHEMA, tables, [name])[name]
            print(f"  loaded {SCHEMA}.{name:<12} {counts[name]:>10,} rows {time.time() - t0:5.1f}s")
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
