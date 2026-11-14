"""
Generate the Hospitality demo dataset (schemas opera, simphony, sapb1_hotel).

Company: Cascade Hotels & Resorts, four US properties (~1,050 rooms) and
eight F&B outlets, three systems:
  opera        Oracle Opera-style PMS: properties, rooms, reservations, nightly
               room revenue, daily room inventory, budgets
  simphony     Oracle Simphony-style POS: revenue centers, menu items, guest
               checks and check lines, employees and time cards
  sapb1_hotel  SAP Business One back office: ingredients, vendors, purchase
               orders, goods receipts and A/P invoices per outlet storeroom,
               recipes (menu item -> ingredient)
Cross-system keys: sapb1_hotel.owhs.u_rvc_number = simphony revenue center,
simphony.guest_check.reservation_id = opera reservation (room charges),
kd_recipe.menu_item_id = simphony menu item. ~2 years of history up to
--as-of plus ~90 days of reservations on the books. All money USD.

Mechanics, not paint: rooms are capped by capacity (the conference sells out),
purchases follow recipe usage x weekly ingredient price (beef inflation shows
up as food cost %), in-room dining labor is mostly a fixed crew (cost per
cover rises when orders fall).

Planted storylines (asserted at the end of every run):
  - Seattle lost its biggest corporate account ~6 months ago: midweek
    occupancy down ~14 points, RevPAR below budget
  - Scottsdale ADR up ~12% but OTA share of room nights rising (commissions)
  - city-wide conference at Denver ~3 weeks ago: sold out at ~1.6x ADR
  - OTA bookings cancel far more often than direct bookings
  - beef up ~30% in 4 months: steakhouse food cost from ~29% to ~34%
  - in-room dining orders falling, labor cost per cover up sharply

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
from demo_common.timeseries import monday, us_holidays  # noqa: E402
from catalog import (  # noqa: E402
    BEEF_RISE, CHANNELS, COMPANY_ACCOUNTS, CONFERENCE, INGREDIENTS, IRD_RVC, MEAL_PERIODS, MENU, PROPERTIES,
    RATE_PLANS, REVENUE_CENTERS, ROOM_TYPES, SEGMENTS, STEAKHOUSE_RVC, VENDORS,
)

SEED = 20261116
SCHEMAS = ["opera", "simphony", "sapb1_hotel"]
HISTORY_DAYS = 730
FUTURE_DAYS = 90
LOST_ACCOUNT_DAYS = 182
OTA_SHIFT_DAYS = 182
IRD_DECLINE_DAYS = 270
BEEF_RISE_DAYS = 120
CHECK_SCALE = 0.75

DDL = """
CREATE SCHEMA opera;
COMMENT ON SCHEMA opera IS 'Synthetic Oracle Opera-style property management (PMS) data for Cascade Hotels & Resorts (KDAPT demo). Money in USD.';
CREATE SCHEMA simphony;
COMMENT ON SCHEMA simphony IS 'Synthetic Oracle Simphony-style point-of-sale (POS) data for the Cascade Hotels & Resorts restaurants and bars (KDAPT demo).';
CREATE SCHEMA sapb1_hotel;
COMMENT ON SCHEMA sapb1_hotel IS 'Synthetic SAP Business One back-office data (F&B purchasing and payables) for Cascade Hotels & Resorts (KDAPT demo).';

CREATE TABLE opera.property (
    property_code   varchar(5) PRIMARY KEY,
    property_name   varchar(60) NOT NULL,
    city            varchar(30) NOT NULL,
    state           varchar(2) NOT NULL,
    property_type   varchar(15) NOT NULL,
    total_rooms     integer NOT NULL
);
CREATE TABLE opera.room_type (
    property_code   varchar(5) NOT NULL REFERENCES opera.property(property_code),
    room_type       varchar(5) NOT NULL,
    room_type_name  varchar(40) NOT NULL,
    room_count      integer NOT NULL,
    PRIMARY KEY (property_code, room_type)
);
CREATE TABLE opera.room (
    room_id         varchar(10) PRIMARY KEY,
    property_code   varchar(5) NOT NULL REFERENCES opera.property(property_code),
    room_number     varchar(6) NOT NULL,
    room_type       varchar(5) NOT NULL,
    floor           integer NOT NULL
);
CREATE TABLE opera.market_segment (
    segment_code    varchar(15) PRIMARY KEY,
    description     varchar(60) NOT NULL
);
CREATE TABLE opera.booking_channel (
    channel_code    varchar(10) PRIMARY KEY,
    channel_name    varchar(40) NOT NULL,
    commission_pct  numeric(5,2) NOT NULL
);
CREATE TABLE opera.rate_plan (
    rate_code       varchar(6) PRIMARY KEY,
    rate_name       varchar(50) NOT NULL,
    discount_pct    numeric(5,2) NOT NULL,
    refundable      boolean NOT NULL
);
CREATE TABLE opera.company_profile (
    company_id      integer PRIMARY KEY,
    company_name    varchar(60) NOT NULL,
    home_property   varchar(5) REFERENCES opera.property(property_code),
    account_status  varchar(10) NOT NULL,
    status_date     date
);
CREATE TABLE opera.reservation (
    reservation_id     integer PRIMARY KEY,
    confirmation_no    varchar(12) NOT NULL UNIQUE,
    property_code      varchar(5) NOT NULL REFERENCES opera.property(property_code),
    booking_date       date NOT NULL,
    arrival_date       date NOT NULL,
    departure_date     date NOT NULL,
    nights             integer NOT NULL,
    room_type          varchar(5) NOT NULL,
    room_id            varchar(10) REFERENCES opera.room(room_id),
    adults             integer NOT NULL,
    segment_code       varchar(15) NOT NULL REFERENCES opera.market_segment(segment_code),
    channel_code       varchar(10) NOT NULL REFERENCES opera.booking_channel(channel_code),
    rate_code          varchar(6) NOT NULL REFERENCES opera.rate_plan(rate_code),
    company_id         integer REFERENCES opera.company_profile(company_id),
    reservation_status varchar(12) NOT NULL,
    cancellation_date  date,
    avg_daily_rate     numeric(10,2) NOT NULL,
    total_room_revenue numeric(12,2) NOT NULL,
    commission_amount  numeric(10,2) NOT NULL
);
CREATE TABLE opera.reservation_daily (
    reservation_id   integer NOT NULL REFERENCES opera.reservation(reservation_id),
    stay_date        date NOT NULL,
    property_code    varchar(5) NOT NULL REFERENCES opera.property(property_code),
    room_revenue     numeric(10,2) NOT NULL,
    PRIMARY KEY (reservation_id, stay_date)
);
CREATE TABLE opera.room_inventory_daily (
    property_code     varchar(5) NOT NULL REFERENCES opera.property(property_code),
    business_date     date NOT NULL,
    physical_rooms    integer NOT NULL,
    out_of_order      integer NOT NULL,
    rooms_available   integer NOT NULL,
    rooms_sold        integer NOT NULL,
    PRIMARY KEY (property_code, business_date)
);
CREATE TABLE opera.property_budget (
    property_code     varchar(5) NOT NULL REFERENCES opera.property(property_code),
    budget_month      date NOT NULL,
    budget_occupancy_pct  numeric(5,1) NOT NULL,
    budget_adr        numeric(10,2) NOT NULL,
    budget_revpar     numeric(10,2) NOT NULL,
    budget_room_revenue numeric(14,2) NOT NULL,
    PRIMARY KEY (property_code, budget_month)
);

CREATE TABLE simphony.revenue_center (
    rvc_number      integer PRIMARY KEY,
    rvc_name        varchar(40) NOT NULL,
    property_code   varchar(5) NOT NULL,
    rvc_type        varchar(20) NOT NULL,
    seats           integer NOT NULL
);
CREATE TABLE simphony.meal_period (
    meal_period_id  integer PRIMARY KEY,
    name            varchar(20) NOT NULL
);
CREATE TABLE simphony.menu_item (
    menu_item_id    integer PRIMARY KEY,
    rvc_number      integer NOT NULL REFERENCES simphony.revenue_center(rvc_number),
    item_name       varchar(60) NOT NULL,
    major_group     varchar(10) NOT NULL,
    family_group    varchar(20) NOT NULL,
    menu_price      numeric(8,2) NOT NULL
);
CREATE TABLE simphony.employee (
    employee_id     integer PRIMARY KEY,
    rvc_number      integer NOT NULL REFERENCES simphony.revenue_center(rvc_number),
    job_title       varchar(20) NOT NULL,
    hourly_wage     numeric(6,2) NOT NULL
);
CREATE TABLE simphony.guest_check (
    check_id        integer PRIMARY KEY,
    rvc_number      integer NOT NULL REFERENCES simphony.revenue_center(rvc_number),
    business_date   date NOT NULL,
    meal_period_id  integer NOT NULL REFERENCES simphony.meal_period(meal_period_id),
    covers          integer NOT NULL,
    employee_id     integer REFERENCES simphony.employee(employee_id),
    reservation_id  integer,
    subtotal        numeric(10,2) NOT NULL,
    discount_total  numeric(10,2) NOT NULL,
    check_total     numeric(10,2) NOT NULL
);
CREATE TABLE simphony.check_detail (
    check_id        integer NOT NULL REFERENCES simphony.guest_check(check_id),
    line_number     integer NOT NULL,
    menu_item_id    integer NOT NULL REFERENCES simphony.menu_item(menu_item_id),
    quantity        integer NOT NULL,
    unit_price      numeric(8,2) NOT NULL,
    discount_amount numeric(8,2) NOT NULL,
    line_total      numeric(10,2) NOT NULL,
    PRIMARY KEY (check_id, line_number)
);
CREATE TABLE simphony.time_card (
    time_card_id    integer PRIMARY KEY,
    employee_id     integer NOT NULL REFERENCES simphony.employee(employee_id),
    rvc_number      integer NOT NULL REFERENCES simphony.revenue_center(rvc_number),
    business_date   date NOT NULL,
    hours_worked    numeric(5,2) NOT NULL,
    labor_cost      numeric(8,2) NOT NULL
);

CREATE TABLE sapb1_hotel.ocrd (
    cardcode   varchar(10) PRIMARY KEY,
    cardname   varchar(60) NOT NULL,
    cardtype   char(1) NOT NULL,
    u_city     varchar(30)
);
CREATE TABLE sapb1_hotel.owhs (
    whscode       varchar(10) PRIMARY KEY,
    whsname       varchar(60) NOT NULL,
    u_property    varchar(5) NOT NULL,
    u_rvc_number  integer NOT NULL
);
CREATE TABLE sapb1_hotel.oitm (
    itemcode      varchar(20) PRIMARY KEY,
    itemname      varchar(60) NOT NULL,
    invntryuom    varchar(6) NOT NULL,
    u_category    varchar(20) NOT NULL,
    avgprice      numeric(10,2) NOT NULL,
    cardcode      varchar(10) NOT NULL REFERENCES sapb1_hotel.ocrd(cardcode)
);
CREATE TABLE sapb1_hotel.oitw (
    itemcode   varchar(20) NOT NULL REFERENCES sapb1_hotel.oitm(itemcode),
    whscode    varchar(10) NOT NULL REFERENCES sapb1_hotel.owhs(whscode),
    onhand     numeric(10,2) NOT NULL,
    PRIMARY KEY (itemcode, whscode)
);
CREATE TABLE sapb1_hotel.kd_recipe (
    menu_item_id   integer NOT NULL,
    itemcode       varchar(20) NOT NULL REFERENCES sapb1_hotel.oitm(itemcode),
    quantity       numeric(10,4) NOT NULL,
    PRIMARY KEY (menu_item_id, itemcode)
);
CREATE TABLE sapb1_hotel.opor (
    docentry    integer PRIMARY KEY,
    docnum      integer NOT NULL,
    docdate     date NOT NULL,
    docduedate  date NOT NULL,
    cardcode    varchar(10) NOT NULL REFERENCES sapb1_hotel.ocrd(cardcode),
    whscode     varchar(10) NOT NULL REFERENCES sapb1_hotel.owhs(whscode),
    doctotal    numeric(12,2) NOT NULL
);
CREATE TABLE sapb1_hotel.por1 (
    docentry   integer NOT NULL REFERENCES sapb1_hotel.opor(docentry),
    linenum    integer NOT NULL,
    itemcode   varchar(20) NOT NULL REFERENCES sapb1_hotel.oitm(itemcode),
    quantity   numeric(10,2) NOT NULL,
    price      numeric(10,2) NOT NULL,
    linetotal  numeric(12,2) NOT NULL,
    PRIMARY KEY (docentry, linenum)
);
CREATE TABLE sapb1_hotel.opdn (
    docentry    integer PRIMARY KEY,
    docnum      integer NOT NULL,
    docdate     date NOT NULL,
    cardcode    varchar(10) NOT NULL REFERENCES sapb1_hotel.ocrd(cardcode),
    whscode     varchar(10) NOT NULL REFERENCES sapb1_hotel.owhs(whscode),
    doctotal    numeric(12,2) NOT NULL
);
CREATE TABLE sapb1_hotel.pdn1 (
    docentry   integer NOT NULL REFERENCES sapb1_hotel.opdn(docentry),
    linenum    integer NOT NULL,
    itemcode   varchar(20) NOT NULL REFERENCES sapb1_hotel.oitm(itemcode),
    quantity   numeric(10,2) NOT NULL,
    price      numeric(10,2) NOT NULL,
    linetotal  numeric(12,2) NOT NULL,
    whscode    varchar(10) NOT NULL REFERENCES sapb1_hotel.owhs(whscode),
    baseentry  integer NOT NULL REFERENCES sapb1_hotel.opor(docentry),
    PRIMARY KEY (docentry, linenum)
);
CREATE TABLE sapb1_hotel.opch (
    docentry    integer PRIMARY KEY,
    docnum      integer NOT NULL,
    docdate     date NOT NULL,
    docduedate  date NOT NULL,
    cardcode    varchar(10) NOT NULL REFERENCES sapb1_hotel.ocrd(cardcode),
    whscode     varchar(10) NOT NULL REFERENCES sapb1_hotel.owhs(whscode),
    doctotal    numeric(12,2) NOT NULL,
    paidtodate  numeric(12,2) NOT NULL
);
CREATE INDEX ix_res_property_arrival ON opera.reservation(property_code, arrival_date);
CREATE INDEX ix_resd_date ON opera.reservation_daily(property_code, stay_date);
CREATE INDEX ix_check_rvc_date ON simphony.guest_check(rvc_number, business_date);
CREATE INDEX ix_detail_item ON simphony.check_detail(menu_item_id);
"""

COMMENTS = """
COMMENT ON TABLE opera.property IS 'Hotels (Opera resorts): Seattle business hotel, Scottsdale resort, Denver airport hotel, Portland boutique hotel.';
COMMENT ON TABLE opera.room_type IS 'Room types per property and how many rooms of each.';
COMMENT ON TABLE opera.room IS 'Physical rooms.';
COMMENT ON TABLE opera.market_segment IS 'Market segments: Corporate, Leisure, Group, Government, Airline Crew.';
COMMENT ON TABLE opera.booking_channel IS 'Booking channels (sources) with the commission % paid: brand website, call center, OTAs (online travel agencies TripNest and StayFinder), GDS/travel agents, group sales, walk-in.';
COMMENT ON TABLE opera.rate_plan IS 'Rate codes: BAR (best available), advance purchase, corporate, group, government, crew, package.';
COMMENT ON TABLE opera.company_profile IS 'Corporate accounts; account_status Active/Lost with status_date.';
COMMENT ON TABLE opera.reservation IS 'Reservations: stay dates, room type, segment, channel, rate code, company, status (Checked Out, In House, Reserved = future on the books, Cancelled, No Show), average daily rate (ADR), room revenue and channel commission.';
COMMENT ON TABLE opera.reservation_daily IS 'One row per occupied room night (stay_date) with that night''s room revenue. Rooms sold = COUNT of rows; ADR = SUM(room_revenue) / COUNT(*).';
COMMENT ON TABLE opera.room_inventory_daily IS 'Daily room inventory per property: physical rooms, out of order, rooms available and rooms sold. Occupancy % = rooms_sold / rooms_available * 100; RevPAR = room revenue / rooms_available.';
COMMENT ON TABLE opera.property_budget IS 'Monthly budget per property: occupancy %, ADR, RevPAR and room revenue.';
COMMENT ON TABLE simphony.revenue_center IS 'F&B outlets (Simphony revenue centers, RVC) per property: restaurants, bars, cafe, in-room dining.';
COMMENT ON TABLE simphony.meal_period IS 'Meal periods: Breakfast, Lunch, Dinner, Late Night.';
COMMENT ON TABLE simphony.menu_item IS 'Menu items per outlet with major group (Food/Beverage), family group (e.g. Steaks, Cocktails) and menu price.';
COMMENT ON TABLE simphony.employee IS 'Outlet employees with job title and hourly wage.';
COMMENT ON TABLE simphony.guest_check IS 'Guest checks (bills): outlet, business date, meal period, covers (guests served), totals. reservation_id is set when the check was charged to a hotel room (Opera reservation).';
COMMENT ON TABLE simphony.check_detail IS 'Check lines: menu item, quantity, price, discount and line total. F&B revenue = SUM(line_total).';
COMMENT ON TABLE simphony.time_card IS 'Employee time cards: hours worked and labor cost per outlet per day. Labor cost per cover = SUM(labor_cost) / SUM(guest_check.covers).';
COMMENT ON TABLE sapb1_hotel.ocrd IS 'Business partners (cardtype S = food & beverage vendors).';
COMMENT ON TABLE sapb1_hotel.owhs IS 'Storerooms, one per outlet; u_rvc_number links to simphony.revenue_center.rvc_number.';
COMMENT ON TABLE sapb1_hotel.oitm IS 'Ingredients and beverages purchased (u_category Meat, Seafood, Produce, Dairy, Bakery, Beverage), current average price.';
COMMENT ON TABLE sapb1_hotel.oitw IS 'Ingredient stock on hand per storeroom.';
COMMENT ON TABLE sapb1_hotel.kd_recipe IS 'Recipes (user-defined table @KD_RECIPE): ingredient quantity per portion of a Simphony menu item (menu_item_id).';
COMMENT ON TABLE sapb1_hotel.opor IS 'Purchase orders per outlet storeroom.';
COMMENT ON TABLE sapb1_hotel.por1 IS 'Purchase order lines.';
COMMENT ON TABLE sapb1_hotel.opdn IS 'Goods receipts (deliveries) per storeroom.';
COMMENT ON TABLE sapb1_hotel.pdn1 IS 'Goods receipt lines: quantity, unit price paid, line total. Food cost % of an outlet = food purchases received (non-Beverage items) / food revenue from Simphony * 100 for the same period.';
COMMENT ON TABLE sapb1_hotel.opch IS 'A/P invoices from vendors per storeroom, with amount paid to date.';
"""

# Cross-system keys, added after loading: they let wren-ui relate Opera,
# Simphony and SAP B1 models so questions can join across the three systems.
CROSS_SYSTEM_FKS = """
ALTER TABLE simphony.revenue_center ADD CONSTRAINT fk_rvc_property
    FOREIGN KEY (property_code) REFERENCES opera.property(property_code);
ALTER TABLE simphony.guest_check ADD CONSTRAINT fk_check_reservation
    FOREIGN KEY (reservation_id) REFERENCES opera.reservation(reservation_id);
ALTER TABLE sapb1_hotel.owhs ADD CONSTRAINT fk_storeroom_rvc
    FOREIGN KEY (u_rvc_number) REFERENCES simphony.revenue_center(rvc_number);
ALTER TABLE sapb1_hotel.owhs ADD CONSTRAINT fk_storeroom_property
    FOREIGN KEY (u_property) REFERENCES opera.property(property_code);
ALTER TABLE sapb1_hotel.kd_recipe ADD CONSTRAINT fk_recipe_menu_item
    FOREIGN KEY (menu_item_id) REFERENCES simphony.menu_item(menu_item_id);
"""

# Curated KPI view across systems: SAP B1 purchases per outlet storeroom vs
# Simphony sales per outlet, one row per outlet per month.
KPI_VIEWS = """
CREATE VIEW sapb1_hotel.v_outlet_food_cost_monthly AS
WITH buy AS (SELECT w.u_rvc_number AS rvc_number, DATE_TRUNC('month', d.docdate)::date AS month,
                    SUM(l.linetotal) FILTER (WHERE i.u_category <> 'Beverage') AS food_purchases,
                    SUM(l.linetotal) FILTER (WHERE i.u_category = 'Beverage') AS beverage_purchases
             FROM sapb1_hotel.pdn1 l
             JOIN sapb1_hotel.opdn d ON d.docentry = l.docentry
             JOIN sapb1_hotel.oitm i ON i.itemcode = l.itemcode
             JOIN sapb1_hotel.owhs w ON w.whscode = l.whscode
             GROUP BY 1, 2),
     sales AS (SELECT c.rvc_number, DATE_TRUNC('month', c.business_date)::date AS month,
                      SUM(x.line_total) FILTER (WHERE m.major_group = 'Food') AS food_revenue,
                      SUM(x.line_total) FILTER (WHERE m.major_group = 'Beverage') AS beverage_revenue
               FROM simphony.check_detail x
               JOIN simphony.guest_check c ON c.check_id = x.check_id
               JOIN simphony.menu_item m ON m.menu_item_id = x.menu_item_id
               GROUP BY 1, 2)
SELECT r.rvc_number, r.rvc_name AS outlet, r.property_code, s.month,
       s.food_revenue, b.food_purchases, ROUND(100 * b.food_purchases / NULLIF(s.food_revenue, 0), 1) AS food_cost_pct,
       s.beverage_revenue, b.beverage_purchases,
       ROUND(100 * b.beverage_purchases / NULLIF(s.beverage_revenue, 0), 1) AS beverage_cost_pct
FROM sales s
JOIN simphony.revenue_center r ON r.rvc_number = s.rvc_number
LEFT JOIN buy b ON b.rvc_number = s.rvc_number AND b.month = s.month;
COMMENT ON VIEW sapb1_hotel.v_outlet_food_cost_monthly IS 'KPI view across systems: per outlet and month, food and beverage revenue from Simphony vs purchases received in SAP B1, with food cost % and beverage cost %.';
"""

TABLE_ORDER = [
    ("opera", ["property", "room_type", "room", "market_segment", "booking_channel", "rate_plan", "company_profile",
               "reservation", "reservation_daily", "room_inventory_daily", "property_budget"]),
    ("simphony", ["revenue_center", "meal_period", "menu_item", "employee", "guest_check", "check_detail",
                  "time_card"]),
    ("sapb1_hotel", ["ocrd", "owhs", "oitm", "oitw", "kd_recipe", "opor", "por1", "opdn", "pdn1", "opch"]),
]


def season_factor(profile: str, d: dt.date) -> float:
    m = d.month
    if profile == "summer":
        return {12: 0.86, 1: 0.84, 2: 0.88, 6: 1.08, 7: 1.12, 8: 1.12, 9: 1.06}.get(m, 1.0)
    if profile == "winter_sun":
        return {1: 1.18, 2: 1.25, 3: 1.28, 4: 1.12, 5: 0.92, 6: 0.68, 7: 0.62, 8: 0.64, 9: 0.78, 11: 1.02, 12: 1.06}.get(m, 0.95)
    return 1.0


class Generator:
    def __init__(self, as_of: dt.date):
        self.rng = np.random.default_rng(SEED)
        self.as_of = as_of
        self.start = as_of - dt.timedelta(days=HISTORY_DAYS)
        self.n_days = HISTORY_DAYS + FUTURE_DAYS
        self.dates = [self.start + dt.timedelta(days=i) for i in range(self.n_days)]
        self.t = {}

    def di(self, d: dt.date) -> int:
        return (d - self.start).days

    # ── Opera ────────────────────────────────────────────────────────────
    def build_opera_masters(self):
        rng = self.rng
        self.t["property"] = pd.DataFrame([(p[0], p[1], p[2], p[3], p[4], p[5]) for p in PROPERTIES], columns=[
            "property_code", "property_name", "city", "state", "property_type", "total_rooms"])
        rt_rows, rooms = [], []
        self.rooms_by_type = defaultdict(list)
        for p in PROPERTIES:
            counts = [int(round(p[5] * share)) for _c, _n, share, _f in ROOM_TYPES]
            counts[0] += p[5] - sum(counts)
            n = 0
            for (code, name, _s, _f), cnt in zip(ROOM_TYPES, counts):
                rt_rows.append((p[0], code, name, cnt))
                for _ in range(cnt):
                    floor = 2 + n // 30
                    num = f"{floor}{n % 30 + 1:02d}"
                    rid = f"{p[0]}-{num}"
                    rooms.append((rid, p[0], num, code, floor))
                    self.rooms_by_type[(p[0], code)].append(rid)
                    n += 1
        self.t["room_type"] = pd.DataFrame(rt_rows, columns=["property_code", "room_type", "room_type_name", "room_count"])
        self.t["room"] = pd.DataFrame(rooms, columns=["room_id", "property_code", "room_number", "room_type", "floor"])
        self.t["market_segment"] = pd.DataFrame(
            [("Corporate", "Business travelers on company or negotiated rates"),
             ("Leisure", "Vacation and individual leisure travelers"),
             ("Group", "Conferences, weddings and group blocks"),
             ("Government", "Government travelers on per-diem rates"),
             ("Airline Crew", "Contracted airline crew rooms")], columns=["segment_code", "description"])
        self.t["booking_channel"] = pd.DataFrame([(c[0], c[1], c[2]) for c in CHANNELS],
                                                 columns=["channel_code", "channel_name", "commission_pct"])
        self.t["rate_plan"] = pd.DataFrame([(r[0], r[1], round(r[2] * 100, 2), r[3]) for r in RATE_PLANS],
                                           columns=["rate_code", "rate_name", "discount_pct", "refundable"])
        lost_date = self.as_of - dt.timedelta(days=LOST_ACCOUNT_DAYS)
        self.t["company_profile"] = pd.DataFrame(
            [(i + 1, n, prop, "Lost" if flag == "lost" else "Active", lost_date if flag == "lost" else None)
             for i, (n, prop, _sh, flag) in enumerate(COMPANY_ACCOUNTS)],
            columns=["company_id", "company_name", "home_property", "account_status", "status_date"])
        self.lost_date = lost_date

    def build_reservations(self):
        rng = self.rng
        chan = {c[0]: c for c in CHANNELS}
        rate = {r[0]: r for r in RATE_PLANS}
        conf_start = self.as_of + dt.timedelta(days=CONFERENCE[1])
        conf_days = {conf_start + dt.timedelta(days=i) for i in range(CONFERENCE[2])}
        res_rows, night_rows = [], []
        rid = 0
        self.occ = {}
        for p in PROPERTIES:
            pcode, _n, _c, _s, ptype, rooms, (mid, wkd), base_adr, prof, los_avg = p
            occ = np.zeros(self.n_days + 30, dtype=int)
            seg_names = list(SEGMENTS)
            seg_p = np.array([SEGMENTS[s][0][ptype] for s in seg_names])
            seg_p = seg_p / seg_p.sum()
            accounts = [(i + 1, a) for i, a in enumerate(COMPANY_ACCOUNTS) if a[1] == pcode]
            rt_codes = [r[0] for r in ROOM_TYPES]
            rt_p = np.array([r[2] for r in ROOM_TYPES])
            rt_f = {r[0]: r[3] for r in ROOM_TYPES}
            trend_pct = 0.12 if pcode == "SCT" else 0.03
            for di, d in enumerate(self.dates):
                wd = d.weekday()
                base = mid if wd in (0, 1, 2, 3) else wkd
                target = min(0.98, base * season_factor(prof, d))
                demand_mult = 1.0
                if pcode == "SEA" and d >= self.lost_date and wd in (0, 1, 2):
                    demand_mult = 0.80           # Northwind midweek business gone
                if pcode == "DEN" and d in conf_days:
                    demand_mult = 2.4
                if d in us_holidays(d.year) and ptype == "Business":
                    demand_mult *= 0.6
                n_arr = rng.poisson(target * rooms / los_avg * 1.18 * demand_mult)
                for _ in range(n_arr):
                    seg = seg_names[int(rng.choice(len(seg_names), p=seg_p))]
                    if pcode == "SEA" and seg == "Corporate" and d >= self.lost_date and wd in (0, 1, 2) \
                            and rng.random() < 0.0:
                        continue
                    if pcode == "DEN" and d in conf_days:
                        seg = "Group" if rng.random() < 0.6 else seg
                    _shares, seg_rate, lead_mean, los_f = SEGMENTS[seg]
                    los = int(max(1, rng.geometric(1 / max(1.05, los_avg * los_f))))
                    los = min(los, 14)
                    lead = int(rng.exponential(lead_mean))
                    booked = d - dt.timedelta(days=lead)
                    if booked > self.as_of:
                        continue  # not booked yet (future arrivals: only what is on the books)
                    # channel
                    if seg == "Leisure":
                        ota = 0.30
                        if pcode == "SCT":
                            ota = 0.20 if d < self.as_of - dt.timedelta(days=OTA_SHIFT_DAYS) else 0.40
                        r = rng.random()
                        ch = ("OTA-TN" if rng.random() < 0.6 else "OTA-SF") if r < ota else \
                             ("WEB" if r < ota + (1 - ota) * 0.65 else ("CALL" if r < 0.97 else "WALK"))
                    elif seg == "Corporate":
                        ch = str(rng.choice(["GDS", "WEB", "CALL", "OTA-TN"], p=[0.55, 0.25, 0.12, 0.08]))
                    elif seg == "Group":
                        ch = "GRP"
                    elif seg == "Government":
                        ch = str(rng.choice(["GDS", "CALL", "WEB"], p=[0.5, 0.3, 0.2]))
                    else:
                        ch = "CALL"
                    rc = {"Corporate": "CORP", "Group": "GRP", "Government": "GOV", "Airline Crew": "CREW"}.get(seg)
                    if rc is None:
                        rc = str(rng.choice(["BAR", "ADVP", "PKG"], p=[0.6, 0.28, 0.12]))
                    if seg == "Corporate" and rng.random() < 0.35:
                        rc = "BAR"
                    company = None
                    if seg in ("Corporate", "Airline Crew") and accounts:
                        pool = [(cid, a) for cid, a in accounts
                                if (a[3] == "crew") == (seg == "Airline Crew")
                                and not (a[3] == "lost" and d >= self.lost_date)]
                        if pool and rng.random() < 0.75:
                            w = np.array([max(a[2], 0.05) for _cid, a in pool])
                            company = pool[int(rng.choice(len(pool), p=w / w.sum()))][0]
                    c_info = chan[ch]
                    cancelled = rng.random() < (c_info[3] * (0.4 if rc == "ADVP" else 1.0))
                    noshow = (not cancelled) and rng.random() < c_info[4] and d <= self.as_of
                    rt = rt_codes[int(rng.choice(len(rt_codes), p=rt_p))]
                    a_i = di
                    if not cancelled and not noshow:
                        if occ[a_i: a_i + los].max() >= rooms - 2:
                            continue  # sold out: regret
                        occ[a_i: a_i + los] += 1
                    # nightly rates
                    nights = []
                    for k in range(los):
                        nd = d + dt.timedelta(days=k)
                        sf = season_factor(prof, nd) ** (1.6 if pcode == "SCT" else 0.8)
                        dowf = (1.06 if nd.weekday() < 4 else 0.9) if ptype in ("Business", "Airport") else \
                               (1.12 if nd.weekday() in (4, 5) else 0.96)
                        trend = 1 + trend_pct * (nd - self.as_of).days / 365
                        adr = base_adr * rt_f[rt] * sf * dowf * seg_rate * (1 - rate[rc][2]) * trend
                        if pcode == "DEN" and nd in conf_days:
                            adr *= 1.65
                        nights.append((nd, round(float(adr * rng.lognormal(0, 0.05)), 2)))
                    revenue = round(sum(r for _d, r in nights), 2)
                    dep = d + dt.timedelta(days=los)
                    if cancelled:
                        status = "Cancelled"
                    elif noshow:
                        status = "No Show"
                    elif dep <= self.as_of:
                        status = "Checked Out"
                    elif d <= self.as_of:
                        status = "In House"
                    else:
                        status = "Reserved"
                    rid += 1
                    room_id = str(rng.choice(self.rooms_by_type[(pcode, rt)])) if status in ("Checked Out", "In House") else None
                    cancel_date = None
                    if cancelled:
                        span = max(1, (min(d, self.as_of) - booked).days)
                        cancel_date = booked + dt.timedelta(days=int(rng.integers(0, span)))
                    earned = 0.0 if status in ("Cancelled", "No Show") else revenue
                    res_rows.append((rid, f"CX{7000000 + rid}", pcode, booked, d, dep, los, rt, room_id,
                                     int(rng.choice([1, 2], p=[0.6, 0.4])), seg, ch, rc, company, status, cancel_date,
                                     round(revenue / los, 2), earned, round(earned * c_info[2] / 100, 2)))
                    if status not in ("Cancelled", "No Show"):
                        for nd, r in nights:
                            night_rows.append((rid, nd, pcode, r))
            self.occ[pcode] = occ
        res = pd.DataFrame(res_rows, columns=[
            "reservation_id", "confirmation_no", "property_code", "booking_date", "arrival_date", "departure_date",
            "nights", "room_type", "room_id", "adults", "segment_code", "channel_code", "rate_code", "company_id",
            "reservation_status", "cancellation_date", "avg_daily_rate", "total_room_revenue", "commission_amount"])
        res["company_id"] = res["company_id"].astype("Int64")
        self.t["reservation"] = res
        nights = pd.DataFrame(night_rows, columns=["reservation_id", "stay_date", "property_code", "room_revenue"])
        self.t["reservation_daily"] = nights[nights.stay_date < self.dates[-1] + dt.timedelta(days=1)]

    def build_inventory_budget(self):
        rng = self.rng
        nights = self.t["reservation_daily"]
        sold = nights.groupby(["property_code", "stay_date"]).size()
        rev = nights.groupby(["property_code", "stay_date"]).room_revenue.sum()
        rows = []
        for p in PROPERTIES:
            for d in self.dates:
                ooo = int(rng.binomial(p[5], 0.006))
                rows.append((p[0], d, p[5], ooo, p[5] - ooo, int(sold.get((p[0], d), 0))))
        inv = pd.DataFrame(rows, columns=["property_code", "business_date", "physical_rooms", "out_of_order",
                                          "rooms_available", "rooms_sold"])
        inv["rooms_sold"] = np.minimum(inv.rooms_sold, inv.rooms_available)
        self.t["room_inventory_daily"] = inv
        # budget: last year's actuals +4% ADR, +2 pts occupancy (assumes no account loss)
        inv["month"] = [d.replace(day=1) for d in inv.business_date]
        inv["rev"] = [rev.get((p, d), 0.0) for p, d in zip(inv.property_code, inv.business_date)]
        m = inv.groupby(["property_code", "month"]).agg(avail=("rooms_available", "sum"), sold=("rooms_sold", "sum"),
                                                        rev=("rev", "sum")).reset_index()
        b_rows = []
        for _, r in m.iterrows():
            ly = m[(m.property_code == r.property_code) & (m.month == r.month.replace(year=r.month.year - 1))]
            base = ly.iloc[0] if len(ly) else r
            occ = min(97.0, 100 * base.sold / base.avail + 2.0)
            adr = (base.rev / max(base.sold, 1)) * 1.04
            if r.property_code == "SEA" and not len(ly):
                occ = min(97.0, occ)
            revpar = occ / 100 * adr
            b_rows.append((r.property_code, r.month, round(occ, 1), round(adr, 2), round(revpar, 2),
                           round(revpar * r.avail, 2)))
        self.t["property_budget"] = pd.DataFrame(b_rows, columns=[
            "property_code", "budget_month", "budget_occupancy_pct", "budget_adr", "budget_revpar",
            "budget_room_revenue"])
        inv.drop(columns=["month", "rev"], inplace=True)

    # ── Simphony ─────────────────────────────────────────────────────────
    def build_simphony(self):
        rng = self.rng
        self.t["revenue_center"] = pd.DataFrame([(r[0], r[1], r[2], r[3], r[4]) for r in REVENUE_CENTERS],
                                                columns=["rvc_number", "rvc_name", "property_code", "rvc_type", "seats"])
        self.t["meal_period"] = pd.DataFrame(MEAL_PERIODS, columns=["meal_period_id", "name"])
        items, mid = [], 0
        self.menu = defaultdict(list)
        for rvc, _name, _prop, rtype, *_ in REVENUE_CENTERS:
            for grp, fam, name, price, ratio, ingr, pop in MENU[rtype]:
                mid += 1
                p = price * (1.1 if rvc in (201, 203) else 1.0)
                items.append((mid, rvc, name, grp, fam, round(p, 2)))
                self.menu[rvc].append(dict(id=mid, grp=grp, fam=fam, price=round(p, 2), ratio=ratio, ingr=ingr,
                                           pop=pop * rng.uniform(0.7, 1.3)))
        self.t["menu_item"] = pd.DataFrame(items, columns=["menu_item_id", "rvc_number", "item_name", "major_group",
                                                           "family_group", "menu_price"])
        # employees
        emp, eid = [], 0
        self.staff = defaultdict(list)
        jobs = {"Restaurant": [("Server", 18, 8), ("Cook", 24, 6), ("Host", 17, 2), ("Bartender", 19, 2)],
                "Bar": [("Bartender", 19, 5), ("Server", 18, 3), ("Cook", 23, 2)],
                "In-Room Dining": [("IRD Attendant", 19, 5), ("Cook", 24, 4), ("Order Taker", 18, 2)],
                "Cafe": [("Barista", 17, 6), ("Cook", 22, 4), ("Cashier", 16, 3)]}
        for rvc, _name, _prop, rtype, *_ in REVENUE_CENTERS:
            for job, wage, n in jobs[rtype]:
                for _ in range(n):
                    eid += 1
                    emp.append((eid, rvc, job, round(wage * rng.uniform(0.95, 1.12), 2)))
                    self.staff[rvc].append((eid, job, emp[-1][3]))
        self.t["employee"] = pd.DataFrame(emp, columns=["employee_id", "rvc_number", "job_title", "hourly_wage"])

        res = self.t["reservation"]
        in_house = res[res.reservation_status.isin(["Checked Out", "In House"])]
        house = defaultdict(list)
        for r in in_house.itertuples(index=False):
            for k in range(r.nights):
                house[(r.property_code, r.arrival_date + dt.timedelta(days=k))].append(r.reservation_id)
        inv = self.t["room_inventory_daily"].set_index(["property_code", "business_date"])
        meal_by_type = {"Restaurant": ([2, 3], [0.25, 0.75]), "Bar": ([3, 4], [0.55, 0.45]),
                        "In-Room Dining": ([1, 2, 3, 4], [0.35, 0.15, 0.35, 0.15]), "Cafe": ([1, 2], [0.62, 0.38])}
        chk, det, tc = [], [], []
        check_id = tc_id = 0
        ird_start = self.as_of - dt.timedelta(days=IRD_DECLINE_DAYS)
        for d in self.dates[:HISTORY_DAYS]:
            for rvc, _name, prop, rtype, seats, daily, food_share in REVENUE_CENTERS:
                row = inv.loc[(prop, d)]
                occ = row.rooms_sold / row.rooms_available
                prof = next(p[8] for p in PROPERTIES if p[0] == prop)
                mu = daily * CHECK_SCALE * (0.55 + 0.6 * occ) * (1.12 if d.weekday() in (4, 5) else 0.96)
                if rvc == 202:
                    mu *= season_factor("winter_sun", d) ** -0.3  # pool bar busier in warm months
                if rvc == IRD_RVC and d >= ird_start:
                    mu *= 1 - 0.38 * min(1.0, (d - ird_start).days / IRD_DECLINE_DAYS)
                n = rng.poisson(mu)
                menu = self.menu[rvc]
                food = [m for m in menu if m["grp"] == "Food"]
                bev = [m for m in menu if m["grp"] == "Beverage"]
                fp = np.array([m["pop"] for m in food]); fp /= fp.sum()
                bp = np.array([m["pop"] for m in bev]); bp /= bp.sum()
                guests = house.get((prop, d), [])
                servers = [s for s in self.staff[rvc] if s[1] in ("Server", "Bartender", "IRD Attendant", "Barista",
                                                                   "Cashier", "Order Taker")]
                covers_day = 0
                for _ in range(n):
                    check_id += 1
                    covers = int(min(8, 1 + rng.poisson(0.9 if rtype != "Cafe" else 0.3)))
                    n_food = rng.binomial(covers + 1, food_share) if rtype != "Bar" else rng.poisson(0.6)
                    n_bev = rng.poisson(covers * (1 - food_share) * 2.2 + 0.3)
                    lines = [food[int(i)] for i in rng.choice(len(food), size=n_food, p=fp)] + \
                            [bev[int(i)] for i in rng.choice(len(bev), size=n_bev, p=bp)]
                    if not lines:
                        lines = [food[int(rng.choice(len(food), p=fp))]]
                    subtotal = disc_total = 0.0
                    for ln, m in enumerate(lines):
                        disc = m["price"] if rng.random() < 0.015 else 0.0   # manager comp
                        det.append((check_id, ln + 1, m["id"], 1, m["price"], round(disc, 2), round(m["price"] - disc, 2)))
                        subtotal += m["price"]
                        disc_total += disc
                    to_room = guests and (rtype == "In-Room Dining" or rng.random() < 0.3)
                    res_id = int(guests[int(rng.integers(0, len(guests)))]) if to_room else None
                    chk.append((check_id, rvc, d, int(rng.choice(meal_by_type[rtype][0], p=meal_by_type[rtype][1])),
                                covers, servers[int(rng.integers(0, len(servers)))][0], res_id, round(subtotal, 2),
                                round(disc_total, 2), round(subtotal - disc_total, 2)))
                    covers_day += covers
                # time cards: a fixed crew plus hours that flex with covers
                fixed = {"Restaurant": 38, "Bar": 22, "In-Room Dining": 46, "Cafe": 30}[rtype]
                flex = {"Restaurant": 0.28, "Bar": 0.18, "In-Room Dining": 0.12, "Cafe": 0.14}[rtype]
                hours = fixed + flex * covers_day
                crew = self.staff[rvc]
                k = min(len(crew), max(3, int(np.ceil(hours / 7.5))))
                for idx in rng.choice(len(crew), size=k, replace=False):
                    e = crew[int(idx)]
                    h = round(float(hours / k * rng.uniform(0.85, 1.15)), 2)
                    tc_id += 1
                    tc.append((tc_id, e[0], rvc, d, h, round(h * e[2], 2)))
        gc = pd.DataFrame(chk, columns=["check_id", "rvc_number", "business_date", "meal_period_id", "covers",
                                        "employee_id", "reservation_id", "subtotal", "discount_total", "check_total"])
        gc["reservation_id"] = gc["reservation_id"].astype("Int64")
        self.t["guest_check"] = gc
        self.t["check_detail"] = pd.DataFrame(det, columns=["check_id", "line_number", "menu_item_id", "quantity",
                                                            "unit_price", "discount_amount", "line_total"])
        self.t["time_card"] = pd.DataFrame(tc, columns=["time_card_id", "employee_id", "rvc_number", "business_date",
                                                        "hours_worked", "labor_cost"])

    # ── SAP B1 back office ───────────────────────────────────────────────
    def price_index(self, shape: str, d: dt.date) -> float:
        days_ago = (self.as_of - d).days
        if shape == "beef":  # rises over ~2 months starting BEEF_RISE_DAYS ago, then stays up
            return 1 + BEEF_RISE * min(1.0, (BEEF_RISE_DAYS - days_ago) / 60) if days_ago < BEEF_RISE_DAYS else 1.0
        if shape == "mild":
            return 1 + 0.04 * (-days_ago) / 365 + 0.04
        return 1.0

    def build_b1(self):
        rng = self.rng
        self.t["ocrd"] = pd.DataFrame([(c, n, "S", city) for c, n, city in VENDORS],
                                      columns=["cardcode", "cardname", "cardtype", "u_city"])
        whs = [(f"{prop}-{rvc}", f"{name} storeroom", prop, rvc) for rvc, name, prop, *_ in REVENUE_CENTERS]
        self.t["owhs"] = pd.DataFrame(whs, columns=["whscode", "whsname", "u_property", "u_rvc_number"])
        cat = {"V-PPM": "Meat", "V-NWS": "Seafood", "V-EVP": "Produce", "V-MTD": "Dairy", "V-SBK": "Bakery",
               "V-CBD": "Beverage"}
        self.t["oitm"] = pd.DataFrame(
            [(code, name, uom, cat[vend], round(price * self.price_index(shape, self.as_of), 2), vend)
             for code, (name, uom, price, vend, shape) in INGREDIENTS.items()],
            columns=["itemcode", "itemname", "invntryuom", "u_category", "avgprice", "cardcode"])
        # recipes: main ingredient quantity sized to the item's base food-cost ratio
        rec = []
        recipe = {}
        for rvc, items in self.menu.items():
            for m in items:
                name, uom, price, vend, shape = INGREDIENTS[m["ingr"]]
                qty = round(m["price"] * m["ratio"] / price, 4)
                rec.append((m["id"], m["ingr"], qty))
                recipe[m["id"]] = (m["ingr"], qty)
        self.t["kd_recipe"] = pd.DataFrame(rec, columns=["menu_item_id", "itemcode", "quantity"])
        # purchases = recipe usage x that day's price (+ waste). Perishable food is
        # delivered daily (the day before use); beverages weekly on Mondays.
        det = self.t["check_detail"].merge(self.t["guest_check"][["check_id", "rvc_number", "business_date"]],
                                           on="check_id")
        bev_items = {m["id"] for items in self.menu.values() for m in items if INGREDIENTS[m["ingr"]][3] == "V-CBD"}
        is_bev = det.menu_item_id.isin(bev_items).values
        det["week"] = [monday(d) if b else d - dt.timedelta(days=1) for d, b in zip(det.business_date, is_bev)]
        usage = det.groupby(["rvc_number", "week", "menu_item_id"]).quantity.sum().reset_index()
        usage["itemcode"] = [recipe[m][0] for m in usage.menu_item_id]
        usage["qty"] = usage.quantity * np.array([recipe[m][1] for m in usage.menu_item_id])
        need = usage.groupby(["rvc_number", "week", "itemcode"]).qty.sum().reset_index()
        po, por1, pdn, pdn1, opch = [], [], [], [], []
        doc = 0
        prop_by_rvc = {r[0]: r[2] for r in REVENUE_CENTERS}
        for (rvc, week), grp in need.groupby(["rvc_number", "week"]):
            wcode = f"{prop_by_rvc[rvc]}-{rvc}"
            grp = grp.assign(vend=[INGREDIENTS[i][3] for i in grp.itemcode])
            for vend, g2 in grp.groupby("vend"):
                doc += 1
                po_date = week - dt.timedelta(days=4 if vend == "V-CBD" else 2)
                total = 0.0
                for ln, r in enumerate(g2.itertuples(index=False)):
                    name, uom, price, _v, shape = INGREDIENTS[r.itemcode]
                    q = round(r.qty * rng.uniform(1.01, 1.05), 2)          # waste / over-portioning
                    p = round(price * self.price_index(shape, week) * rng.lognormal(0, 0.015), 2)
                    lt = round(q * p, 2)
                    por1.append((doc, ln, r.itemcode, q, p, lt))
                    pdn1.append((doc, ln, r.itemcode, q, p, lt, wcode, doc))
                    total += lt
                po.append((doc, 3_000_000 + doc, po_date, week, vend, wcode, round(total, 2)))
                pdn.append((doc, 3_500_000 + doc, week, vend, wcode, round(total, 2)))
                inv_date = week + dt.timedelta(days=2)
                paid = round(total, 2) if inv_date + dt.timedelta(days=30) <= self.as_of else 0.0
                opch.append((doc, 3_800_000 + doc, inv_date, inv_date + dt.timedelta(days=30), vend, wcode,
                             round(total, 2), paid))
        self.t["opor"] = pd.DataFrame(po, columns=["docentry", "docnum", "docdate", "docduedate", "cardcode", "whscode",
                                                   "doctotal"])
        self.t["por1"] = pd.DataFrame(por1, columns=["docentry", "linenum", "itemcode", "quantity", "price", "linetotal"])
        self.t["opdn"] = pd.DataFrame(pdn, columns=["docentry", "docnum", "docdate", "cardcode", "whscode", "doctotal"])
        self.t["pdn1"] = pd.DataFrame(pdn1, columns=["docentry", "linenum", "itemcode", "quantity", "price", "linetotal",
                                                     "whscode", "baseentry"])
        self.t["opch"] = pd.DataFrame(opch, columns=["docentry", "docnum", "docdate", "docduedate", "cardcode", "whscode",
                                                     "doctotal", "paidtodate"])
        last = need[need.week == need.week.max()]
        self.t["oitw"] = pd.DataFrame(
            [(r.itemcode, f"{prop_by_rvc[r.rvc_number]}-{r.rvc_number}", round(r.qty * rng.uniform(0.3, 0.9), 2))
             for r in last.itertuples(index=False)], columns=["itemcode", "whscode", "onhand"])

    def build(self) -> dict:
        for s in [self.build_opera_masters, self.build_reservations, self.build_inventory_budget,
                  self.build_simphony, self.build_b1]:
            t0 = time.time()
            s()
            print(f"  {s.__name__:<24} {time.time() - t0:5.1f}s")
        return self.t


# ─────────────────────────────────────────────────────────────────────────────
STORY_CHECKS = [
    ("Seattle Mon-Wed occupancy % last 13 weeks vs same weeks last year",
     """SELECT ROUND(100.0 * SUM(rooms_sold) FILTER (WHERE business_date >= %(d91)s AND business_date < %(today)s) / NULLIF(SUM(rooms_available) FILTER (WHERE business_date >= %(d91)s AND business_date < %(today)s), 0), 1),
               ROUND(100.0 * SUM(rooms_sold) FILTER (WHERE business_date >= %(ly91)s AND business_date < %(ly)s) / NULLIF(SUM(rooms_available) FILTER (WHERE business_date >= %(ly91)s AND business_date < %(ly)s), 0), 1)
        FROM opera.room_inventory_daily WHERE property_code = 'SEA' AND EXTRACT(ISODOW FROM business_date) IN (1, 2, 3)""",
     lambda r: r[1] - r[0] >= 10),
    ("Scottsdale OTA share of room nights %: last 6 months vs same months last year",
     """SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE r.channel_code LIKE 'OTA%%' AND n.stay_date >= %(d182)s AND n.stay_date < %(today)s) / NULLIF(COUNT(*) FILTER (WHERE n.stay_date >= %(d182)s AND n.stay_date < %(today)s), 0), 1),
               ROUND(100.0 * COUNT(*) FILTER (WHERE r.channel_code LIKE 'OTA%%' AND n.stay_date >= %(ly182)s AND n.stay_date < %(ly)s) / NULLIF(COUNT(*) FILTER (WHERE n.stay_date >= %(ly182)s AND n.stay_date < %(ly)s), 0), 1)
        FROM opera.reservation_daily n JOIN opera.reservation r USING (reservation_id) WHERE n.property_code = 'SCT'""",
     lambda r: r[0] >= r[1] + 6),
    ("Scottsdale ADR last 6 months vs same months last year",
     """SELECT ROUND(AVG(room_revenue) FILTER (WHERE stay_date >= %(d182)s AND stay_date < %(today)s), 2),
               ROUND(AVG(room_revenue) FILTER (WHERE stay_date >= %(ly182)s AND stay_date < %(ly)s), 2)
        FROM opera.reservation_daily WHERE property_code = 'SCT'""",
     lambda r: r[0] >= r[1] * 1.07),
    ("Denver conference occupancy % and ADR vs month average",
     """SELECT ROUND(100.0 * SUM(i.rooms_sold) FILTER (WHERE i.business_date BETWEEN %(cs)s AND %(ce)s) / NULLIF(SUM(i.rooms_available) FILTER (WHERE i.business_date BETWEEN %(cs)s AND %(ce)s), 0), 1),
               ROUND((SELECT AVG(room_revenue) FROM opera.reservation_daily WHERE property_code = 'DEN' AND stay_date BETWEEN %(cs)s AND %(ce)s)
                     / (SELECT AVG(room_revenue) FROM opera.reservation_daily WHERE property_code = 'DEN' AND stay_date BETWEEN %(cs)s - 30 AND %(cs)s - 1) * 100, 1)
        FROM opera.room_inventory_daily i WHERE i.property_code = 'DEN'""",
     lambda r: r[0] >= 95 and r[1] >= 140),
    ("Cancellation rate %: OTA vs brand website",
     """SELECT ROUND(100.0 * AVG((reservation_status = 'Cancelled')::int) FILTER (WHERE channel_code LIKE 'OTA%%'), 1),
               ROUND(100.0 * AVG((reservation_status = 'Cancelled')::int) FILTER (WHERE channel_code = 'WEB'), 1)
        FROM opera.reservation WHERE arrival_date < %(today)s""",
     lambda r: r[0] >= 1.8 * r[1]),
    ("Steakhouse food cost %: last 2 months vs same 2 months last year",
     """WITH buy AS (SELECT d.docdate, SUM(l.linetotal) AS cost FROM sapb1_hotel.pdn1 l JOIN sapb1_hotel.opdn d USING (docentry)
                     JOIN sapb1_hotel.oitm i USING (itemcode) WHERE l.whscode = 'SEA-101' AND i.u_category <> 'Beverage' GROUP BY d.docdate),
             sales AS (SELECT c.business_date, SUM(x.line_total) AS rev FROM simphony.check_detail x JOIN simphony.guest_check c USING (check_id)
                       JOIN simphony.menu_item m USING (menu_item_id) WHERE c.rvc_number = 101 AND m.major_group = 'Food' GROUP BY c.business_date)
        SELECT ROUND(100 * (SELECT SUM(cost) FROM buy WHERE docdate >= %(d56)s - 1 AND docdate < %(today)s - 1) / (SELECT SUM(rev) FROM sales WHERE business_date >= %(d56)s AND business_date < %(today)s), 1),
               ROUND(100 * (SELECT SUM(cost) FROM buy WHERE docdate >= %(ly56)s - 1 AND docdate < %(ly)s - 1) / (SELECT SUM(rev) FROM sales WHERE business_date >= %(ly56)s AND business_date < %(ly)s), 1)""",
     lambda r: r[0] >= 32 and r[1] <= 30),
    ("In-room dining labor cost per cover: last 3 months vs a year earlier",
     """SELECT ROUND((SELECT SUM(labor_cost) FROM simphony.time_card WHERE rvc_number = 203 AND business_date >= %(d91)s AND business_date < %(today)s)
                    / (SELECT SUM(covers) FROM simphony.guest_check WHERE rvc_number = 203 AND business_date >= %(d91)s AND business_date < %(today)s), 2),
               ROUND((SELECT SUM(labor_cost) FROM simphony.time_card WHERE rvc_number = 203 AND business_date >= %(ly91)s AND business_date < %(ly)s)
                    / (SELECT SUM(covers) FROM simphony.guest_check WHERE rvc_number = 203 AND business_date >= %(ly91)s AND business_date < %(ly)s), 2)""",
     lambda r: r[0] >= 1.3 * r[1]),
    ("Seattle RevPAR vs budget, last 3 full months (%)",
     """WITH rev AS (SELECT DATE_TRUNC('month', stay_date)::date AS m, SUM(room_revenue) AS rev
                     FROM opera.reservation_daily WHERE property_code = 'SEA' GROUP BY 1)
        SELECT ROUND(100 * SUM(r.rev) / SUM(b.budget_room_revenue) - 100, 1), 0
        FROM rev r JOIN opera.property_budget b ON b.property_code = 'SEA' AND b.budget_month = r.m
        WHERE r.m >= %(m3)s AND r.m < %(m0)s""",
     lambda r: r[0] <= -6),
]


def check_stories(cur, as_of: dt.date) -> None:
    m0 = as_of.replace(day=1)
    cs = as_of + dt.timedelta(days=CONFERENCE[1])
    params = {"today": as_of, "d56": as_of - dt.timedelta(days=56), "d91": as_of - dt.timedelta(days=91),
              "d182": as_of - dt.timedelta(days=182), "ly": as_of - dt.timedelta(days=364),
              "ly56": as_of - dt.timedelta(days=420), "ly91": as_of - dt.timedelta(days=455),
              "ly182": as_of - dt.timedelta(days=546), "cs": cs, "ce": cs + dt.timedelta(days=CONFERENCE[2] - 1),
              "m0": m0, "m3": (pd.Timestamp(m0) - pd.DateOffset(months=3)).date()}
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
    print(f"Generating hospitality data as of {as_of} (seed {SEED}) ...")
    tables = Generator(as_of).build()
    with generator_transaction(SCHEMAS, reset) as cur:
        cur.execute(DDL)
        cur.execute(COMMENTS)
        counts = {}
        for schema, names in TABLE_ORDER:
            for name in names:
                t0 = time.time()
                counts[f"{schema}.{name}"] = load_tables(cur, schema, tables, [name])[name]
                print(f"  loaded {schema}.{name:<22} {counts[f'{schema}.{name}']:>9,} rows {time.time() - t0:5.1f}s")
        cur.execute(CROSS_SYSTEM_FKS)
        cur.execute(KPI_VIEWS)
        analyze(cur, SCHEMAS)
        print("Storyline checks:")
        check_stories(cur, as_of)
    print("Committed.")
    return counts


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today())
    p.add_argument("--reset", action="store_true", help="drop and recreate the opera, simphony and sapb1_hotel schemas")
    args = p.parse_args()
    generate(args.as_of, args.reset)
    return 0


if __name__ == "__main__":
    sys.exit(main())
