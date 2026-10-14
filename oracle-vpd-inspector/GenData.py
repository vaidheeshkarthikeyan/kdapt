import argparse
import csv
import random
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Tuple, Optional

import oracledb
from main import load_config, connect


@dataclass
class Config:
    days: int
    sales_min: int
    sales_max: int
    res_min: int
    res_max: int
    properties: int
    guests: int
    reset: bool
    seed: int | None
    batch_size: int
    commit_interval: int
    no_commit: bool
    progress: bool
    rooms_min: int
    rooms_max: int
    room_mix: Dict[str, float]
    restaurants_min: int
    restaurants_max: int
    rvcs_min: int
    rvcs_max: int
    fb_share: float
    menu_size: int
    menu_csv: Optional[str]
    occ_weekday: Optional[float]
    occ_weekend: Optional[float]


FIRST_NAMES = [
    "Avery", "Jordan", "Taylor", "Riley", "Parker", "Casey", "Harper", "Morgan", "Emerson", "Quinn",
    "Alex", "Jamie", "Cameron", "Dylan", "Rowan", "Skyler", "Reese", "Logan", "Finley", "Sage",
]


def _parse_room_mix(mix_str: Optional[str]) -> Dict[str, float]:
    default = {"STD": 0.6, "DLX": 0.25, "SUITE": 0.12, "PENT": 0.03}
    if not mix_str:
        return default
    parts = [p.strip() for p in mix_str.split(",") if p.strip()]
    out: Dict[str, float] = {}
    for p in parts:
        if ":" not in p:
            continue
        k, v = p.split(":", 1)
        k = k.strip().upper()
        try:
            out[k] = float(v)
        except Exception:
            continue
    total = sum(out.values())
    if total <= 0:
        return default
    return {k: v / total for k, v in out.items()}
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Miller", "Davis", "Garcia", "Rodriguez", "Wilson",
    "Martinez", "Anderson", "Taylor", "Thomas", "Hernandez", "Moore", "Martin", "Jackson", "Thompson", "White",
]
CITIES = [
    ("New York", "East"), ("Miami", "South"), ("Chicago", "Midwest"), ("Los Angeles", "West"), ("Seattle", "Northwest"),
    ("Austin", "South"), ("Boston", "East"), ("Denver", "Mountain"), ("San Diego", "West"), ("Orlando", "South"),
]
ROOM_TYPES = ["STD", "DLX", "SUITE", "PENT"]
MARKET_CODES = ["CORP", "LEISURE", "GROUP", "OTA"]
RVC_TEMPLATES = ["Main Dining", "Lobby Bar", "Pool Bar", "Rooftop Lounge", "Coffee Shop"]
MENU_ITEMS = [
    (1001, "Prime Rib", "Food", "Entree"),
    (1002, "Caesar Salad", "Food", "Appetizer"),
    (1003, "Cheesecake", "Food", "Dessert"),
    (2001, "Local IPA", "Beverage", "Beer"),
    (2002, "Old Fashioned", "Beverage", "Cocktail"),
    (2003, "Cabernet Sauvignon", "Beverage", "Wine"),
]


def _reset_data(cur: oracledb.Cursor) -> None:
    # Delete in FK-safe order (facts first, then dims)
    for tbl in [
        "AGG_MONTHLY_OCCUPANCY",
        "AGG_DAILY_OCCUPANCY",
        "AGG_MONTHLY_RVC_SALES",
        "AGG_DAILY_RVC_SALES",
        "AGG_DAILY_RESERVATIONS",
        "ROOM_INVENTORY_DAILY",
        "RA_DP_SALES_DTL",
        "REP_RESERVATION_DETAIL",
        "DIM_ROOMS",
        "DIM_ROOM_TYPES",
        "DIM_REVENUE_CENTERS",
        "DIM_RESTAURANTS",
        "DIM_MEAL_PERIODS",
        "DIM_CHECK_ROUTINGS",
        "DIM_MENU_ITEMS",
        "DIM_GUEST_PROFILES",
        "DIM_PROPERTIES",
    ]:
        cur.execute(f"BEGIN EXECUTE IMMEDIATE 'TRUNCATE TABLE {tbl}'; EXCEPTION WHEN OTHERS THEN DELETE FROM {tbl}; END;")


def _insert_property(cur: oracledb.Cursor, code: str, name: str, city: str, region: str) -> int:
    sql = (
        "INSERT INTO DIM_PROPERTIES (PROPERTY_CODE, PROPERTY_NAME, CITY, REGION) "
        "VALUES (:code, :name, :city, :region) RETURNING PROPERTY_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, code=code, name=name, city=city, region=region, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_rvc(cur: oracledb.Cursor, property_id: int, name: str, rvc_type: str, restaurant_id: int | None) -> int:
    sql = (
        "INSERT INTO DIM_REVENUE_CENTERS (PROPERTY_ID, RVC_NAME, RVC_TYPE, RESTAURANT_ID) "
        "VALUES (:pid, :name, :typ, :rest) RETURNING RVC_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, pid=property_id, name=name, typ=rvc_type, rest=restaurant_id, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_menu_item(cur: oracledb.Cursor, obj_num: int, name: str, major: str, family: str) -> int:
    sql = (
        "INSERT INTO DIM_MENU_ITEMS (OBJECT_NUMBER, ITEM_NAME, MAJOR_GROUP, FAMILY_GROUP) "
        "VALUES (:obj, :name, :major, :family) RETURNING MENU_ITEM_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, obj=obj_num, name=name, major=major, family=family, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_guest(cur: oracledb.Cursor, first: str, last: str, vip: str, level: str) -> int:
    sql = (
        "INSERT INTO DIM_GUEST_PROFILES (FIRST_NAME, LAST_NAME, VIP_STATUS, LOYALTY_LEVEL) "
        "VALUES (:first, :last, :vip, :lvl) RETURNING NAME_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, first=first, last=last, vip=vip, lvl=level, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_restaurant(cur: oracledb.Cursor, property_id: int, name: str, concept: str, cuisine: str, service_style: str, seats: int) -> int:
    sql = (
        "INSERT INTO DIM_RESTAURANTS (PROPERTY_ID, RESTAURANT_NAME, CONCEPT, CUISINE, SERVICE_STYLE, SEATS) "
        "VALUES (:pid, :name, :concept, :cuisine, :svc, :seats) RETURNING RESTAURANT_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, pid=property_id, name=name, concept=concept, cuisine=cuisine, svc=service_style, seats=seats, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_meal_period(cur: oracledb.Cursor, name: str, start: str, end: str, seq: int) -> int:
    sql = (
        "INSERT INTO DIM_MEAL_PERIODS (NAME, START_TIME, END_TIME, SEQUENCE) "
        "VALUES (:n, :s, :e, :seq) RETURNING MEAL_PERIOD_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, n=name, s=start, e=end, seq=seq, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_check_routing(cur: oracledb.Cursor, name: str, desc: str | None) -> int:
    sql = (
        "INSERT INTO DIM_CHECK_ROUTINGS (NAME, DESCRIPTION) VALUES (:n, :d) RETURNING CHECK_ROUTING_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, n=name, d=desc, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_room_type(cur: oracledb.Cursor, code: str, name: str, capacity: int) -> int:
    sql = (
        "INSERT INTO DIM_ROOM_TYPES (CODE, NAME, CAPACITY) VALUES (:c, :n, :cap) RETURNING ROOM_TYPE_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, c=code, n=name, cap=capacity, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_room(cur: oracledb.Cursor, property_id: int, room_number: str, room_type_id: int, status: str = "IN") -> int:
    sql = (
        "INSERT INTO DIM_ROOMS (PROPERTY_ID, ROOM_NUMBER, ROOM_TYPE_ID, STATUS) "
        "VALUES (:pid, :num, :rt, :st) RETURNING ROOM_ID INTO :id"
    )
    id_var = cur.var(oracledb.NUMBER)
    cur.execute(sql, pid=property_id, num=room_number, rt=room_type_id, st=status, id=id_var)
    return int(id_var.getvalue()[0])


def _insert_sale(
    cur: oracledb.Cursor,
    bdate: date,
    property_id: int,
    rvc_id: int,
    menu_item_id: int,
    check_no: int,
    net_amount: float,
    tax_amount: float,
    guest_count: int,
) -> None:
    sql = (
        "INSERT INTO RA_DP_SALES_DTL (BUSINESS_DATE, PROPERTY_ID, RVC_ID, MENU_ITEM_ID, CHECK_NUMBER, NET_AMOUNT, TAX_AMOUNT, GUEST_COUNT) "
        "VALUES (:bdate, :pid, :rvc, :mid, :chk, :net, :tax, :gcnt)"
    )
    cur.execute(
        sql,
        bdate=bdate,
        pid=property_id,
        rvc=rvc_id,
        mid=menu_item_id,
        chk=check_no,
        net=net_amount,
        tax=tax_amount,
        gcnt=guest_count,
    )


def _insert_reservation(
    cur: oracledb.Cursor,
    property_id: int,
    guest_id: int,
    arr_date: date,
    dep_date: date,
    room_type: str,
    total_rev: float,
    market_code: str,
) -> None:
    sql = (
        "INSERT INTO REP_RESERVATION_DETAIL (PROPERTY_ID, NAME_ID, ARRIVAL_DATE, DEPARTURE_DATE, ROOM_TYPE, TOTAL_REVENUE, MARKET_CODE) "
        "VALUES (:pid, :gid, :arr, :dep, :rtype, :trev, :mkt)"
    )
    cur.execute(sql, pid=property_id, gid=guest_id, arr=arr_date, dep=dep_date, rtype=room_type, trev=total_rev, mkt=market_code)


def _executemany_sales(cur: oracledb.Cursor, rows: List[dict]) -> None:
    if not rows:
        return
    sql = (
        "INSERT INTO RA_DP_SALES_DTL (BUSINESS_DATE, PROPERTY_ID, RVC_ID, RESTAURANT_ID, MENU_ITEM_ID, MEAL_PERIOD_ID, CHECK_ROUTING_ID, CHECK_NUMBER, GUEST_COUNT, GROSS_AMOUNT, DISCOUNT_AMOUNT, NET_AMOUNT, TAX_AMOUNT, SERVICE_CHARGE_AMOUNT, GRATUITY_AMOUNT, OTHER_CHARGES) "
        "VALUES (:bdate, :pid, :rvc, :rest, :mid, :mpid, :crid, :chk, :gcnt, :gross, :disc, :net, :tax, :svc, :grat, :other)"
    )
    cur.executemany(sql, rows)


def _executemany_resv(cur: oracledb.Cursor, rows: List[dict]) -> None:
    if not rows:
        return
    sql = (
        "INSERT INTO REP_RESERVATION_DETAIL (PROPERTY_ID, NAME_ID, ARRIVAL_DATE, DEPARTURE_DATE, ROOM_TYPE, TOTAL_REVENUE, MARKET_CODE) "
        "VALUES (:pid, :gid, :arr, :dep, :rtype, :trev, :mkt)"
    )
    cur.executemany(sql, rows)


def _maybe_commit(conn: oracledb.Connection, total_rows: int, cfg: Config) -> int:
    if cfg.no_commit:
        return total_rows
    if cfg.commit_interval > 0 and total_rows >= cfg.commit_interval:
        conn.commit()
        return 0
    return total_rows


def _weekend_multiplier(d: date) -> float:
    # 5=Saturday, 6=Sunday per datetime.weekday()
    return 1.5 if d.weekday() in (4, 5) else 1.0  # boost Fri/Sat


def _seed_dimensions(
    cur: oracledb.Cursor, cfg: Config
) -> Tuple[
    List[int],
    Dict[int, List[int]],
    Dict[int, int],
    List[int],
    Dict[str, int],
    Dict[str, int],
    Dict[str, int],
    Dict[int, Dict[int, int]],
    List[int],
]:
    # Properties
    property_ids: List[int] = []
    for i in range(cfg.properties):
        code = f"P{i+1:03d}"
        city, region = random.choice(CITIES)
        name = f"{city} {random.choice(['Hotel', 'Resort', 'Suites', 'Inn'])}"
        pid = _insert_property(cur, code, name, city, region)
        property_ids.append(pid)

    restaurants_by_property: Dict[int, List[int]] = {}
    for pid in property_ids:
        rest_count = random.randint(max(1, cfg.restaurants_min), max(cfg.restaurants_min, cfg.restaurants_max))
        rest_ids: List[int] = []
        for _ in range(rest_count):
            rname = random.choice(["Steakhouse", "Seafood Grill", "Tapas Bar", "Coffee House", "Asian Bistro", "Italian Trattoria"])
            concept = random.choice(["Fine Dining", "Casual", "Bar", "Cafe"])
            cuisine = random.choice(["American", "Italian", "Asian", "Mexican", "Mediterranean"])
            svc = random.choice(["Table", "Counter"])
            seats = random.randint(40, 180)
            rest_ids.append(_insert_restaurant(cur, pid, rname, concept, cuisine, svc, seats))
        restaurants_by_property[pid] = rest_ids

    rvc_by_property: Dict[int, List[int]] = {}
    rvc_to_restaurant: Dict[int, int] = {}
    for pid in property_ids:
        rvc_count = random.randint(max(1, cfg.rvcs_min), max(cfg.rvcs_min, cfg.rvcs_max))
        rvc_ids: List[int] = []
        for n in range(rvc_count):
            rname = random.choice(RVC_TEMPLATES)
            is_fb = random.random() < max(0.0, min(1.0, cfg.fb_share))
            rtype = "F&B" if is_fb else random.choice(["Retail", "Spa"])
            rest = random.choice(restaurants_by_property[pid]) if is_fb else None
            rid = _insert_rvc(cur, pid, rname, rtype, rest)
            rvc_ids.append(rid)
            if rest is not None:
                rvc_to_restaurant[rid] = rest
        rvc_by_property[pid] = rvc_ids

    menu_ids: List[int] = []
    items: List[Tuple[int, str, str, str]] = []
    if cfg.menu_csv:
        try:
            with open(cfg.menu_csv, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    try:
                        obj = int(row.get("object_number") or row.get("OBJECT_NUMBER") or 0)
                    except Exception:
                        obj = 0
                    nm = row.get("item_name") or row.get("ITEM_NAME") or "Item"
                    maj = row.get("major_group") or row.get("MAJOR_GROUP") or "Food"
                    fam = row.get("family_group") or row.get("FAMILY_GROUP") or "General"
                    items.append((obj, nm, maj, fam))
        except Exception:
            items = []
    if not items:
        items.extend(MENU_ITEMS)
        target = cfg.menu_size if cfg.menu_size and cfg.menu_size > len(items) else len(items)
        next_obj = max([i[0] for i in items]) + 1 if items and items[0][0] else 3000
        majors = ["Food", "Beverage"]
        families = [
            "Appetizer", "Entree", "Dessert", "Side", "Vegan", "Gluten Free",
            "Beer", "Wine", "Cocktail", "Coffee", "Tea", "Soft Drink"
        ]
        bases = [
            "Burger", "Pasta", "Salmon", "Tacos", "Curry", "Pizza", "Sushi", "Stew", "Wrap", "Bowl",
            "Lager", "IPA", "Stout", "Merlot", "Chardonnay", "Margarita", "Espresso", "Latte"
        ]
        while len(items) < target:
            base = random.choice(bases)
            if random.random() < 0.5:
                maj = "Food"
                fam = random.choice(["Appetizer", "Entree", "Dessert", "Side", "Vegan"])
            else:
                maj = "Beverage"
                fam = random.choice(["Beer", "Wine", "Cocktail", "Coffee", "Tea", "Soft Drink"])
            name = base if maj == "Food" else f"{base} Drink"
            items.append((next_obj, name, maj, fam))
            next_obj += 1
    for obj, name, major, family in items:
        menu_ids.append(_insert_menu_item(cur, obj, name, major, family))

    # Meal periods
    meal_periods = [
        ("Breakfast", "06:00", "10:59", 1),
        ("Lunch", "11:00", "15:59", 2),
        ("Dinner", "16:00", "21:59", 3),
        ("Late Night", "22:00", "02:59", 4),
    ]
    meal_period_ids: Dict[str, int] = {}
    for n, s, e, seq in meal_periods:
        meal_period_ids[n] = _insert_meal_period(cur, n, s, e, seq)

    # Check routings
    routings = [
        ("Dining", "Table service"),
        ("Bar", "Beverage service"),
        ("To-Go", "Takeaway"),
        ("Room Service", "In-room dining"),
    ]
    check_routing_ids: Dict[str, int] = {}
    for n, d in routings:
        check_routing_ids[n] = _insert_check_routing(cur, n, d)

    # Room types
    room_type_specs = {
        "STD": ("Standard", 2),
        "DLX": ("Deluxe", 3),
        "SUITE": ("Suite", 4),
        "PENT": ("Penthouse", 4),
    }
    room_type_ids: Dict[str, int] = {}
    for code, (nm, cap) in room_type_specs.items():
        room_type_ids[code] = _insert_room_type(cur, code, nm, cap)

    rooms_per_property_by_type: Dict[int, Dict[int, int]] = {}
    for pid in property_ids:
        total_rooms = random.randint(max(1, cfg.rooms_min), max(cfg.rooms_min, cfg.rooms_max))
        rmix = cfg.room_mix if cfg.room_mix else {"STD": 0.6, "DLX": 0.25, "SUITE": 0.12, "PENT": 0.03}
        counts_by_code: Dict[str, int] = {}
        remaining = total_rooms
        codes = list(rmix.keys())
        for code in codes[:-1]:
            cnt = int(total_rooms * rmix.get(code, 0))
            counts_by_code[code] = cnt
            remaining -= cnt
        last_code = codes[-1]
        counts_by_code[last_code] = remaining
        by_type_ids: Dict[int, int] = {}
        room_no = 100
        for code, count in counts_by_code.items():
            rt_id = room_type_ids[code]
            by_type_ids[rt_id] = count
            for i in range(count):
                room_no += 1
                _insert_room(cur, pid, str(room_no), rt_id)
        rooms_per_property_by_type[pid] = by_type_ids

    # Guests
    guest_ids: List[int] = []
    for i in range(cfg.guests):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        vip = "VIP" if random.random() < 0.1 else "Standard"
        level = random.choice(["Silver", "Gold", "Platinum"]) if vip == "VIP" else random.choice(["Member", "Silver"])
        guest_ids.append(_insert_guest(cur, first, last, vip, level))

    return (
        property_ids,
        rvc_by_property,
        rvc_to_restaurant,
        menu_ids,
        meal_period_ids,
        check_routing_ids,
        room_type_ids,
        rooms_per_property_by_type,
        guest_ids,
    )


def _generate_facts(
    conn: oracledb.Connection,
    cur: oracledb.Cursor,
    cfg: Config,
    property_ids: List[int],
    rvc_map: Dict[int, List[int]],
    rvc_to_restaurant: Dict[int, int],
    menu_ids: List[int],
    guest_ids: List[int],
    meal_period_ids: Dict[str, int],
    check_routing_ids: Dict[str, int],
    room_type_ids: Dict[str, int],
    rooms_per_property_by_type: Dict[int, Dict[int, int]],
) -> None:
    today = date.today()
    start = today - timedelta(days=cfg.days)
    check_seq = 10_000
    pending_commits = 0
    # Inventory snapshot per (date, property, room_type)
    inventory: Dict[tuple, Dict[str, float]] = {}

    for offset in range(cfg.days + 1):
        bdate = start + timedelta(days=offset)
        mult = _weekend_multiplier(bdate)
        sales_batch: List[dict] = []
        resv_batch: List[dict] = []
        reservations_made = 0

        # Initialize inventory for this day
        for pid in property_ids:
            by_type = rooms_per_property_by_type.get(pid, {})
            for rt_id, total_rooms in by_type.items():
                ooo = int(total_rooms * random.uniform(0.00, 0.03))
                avail = total_rooms - ooo
                inventory[(bdate, pid, rt_id)] = {
                    "avail": float(avail),
                    "ooo": float(ooo),
                    "sold": 0.0,
                    "revenue": 0.0,
                }

        # Sales per day
        sales_count = random.randint(cfg.sales_min, cfg.sales_max)
        for _ in range(sales_count):
            pid = random.choice(property_ids)
            rvc = random.choice(rvc_map[pid])
            rest = rvc_to_restaurant.get(rvc)
            mid = random.choice(menu_ids)
            base = random.uniform(12.0, 120.0)
            gross = round(base * mult * random.uniform(0.9, 1.2), 2)
            disc = round(gross * (random.choice([0, 0.05, 0.1]) if random.random() < 0.25 else 0), 2)
            net = max(0.0, round(gross - disc, 2))
            tax = round(net * 0.08, 2)
            svc = round(net * (0.10 if random.random() < 0.05 else 0.0), 2)
            grat = round(net * (0.15 if random.random() < 0.30 else 0.0), 2)
            other = round(random.uniform(0.0, 3.0) if random.random() < 0.10 else 0.0, 2)
            gcnt = random.randint(1, 4)
            check_seq += 1
            mp = random.choices(
                [meal_period_ids["Breakfast"], meal_period_ids["Lunch"], meal_period_ids["Dinner"], meal_period_ids["Late Night"]],
                weights=[15, 30, 45, 10],
            )[0]
            cr = random.choices(
                [check_routing_ids["Dining"], check_routing_ids["Bar"], check_routing_ids["To-Go"], check_routing_ids["Room Service"]],
                weights=[60, 25, 10, 5],
            )[0]
            sales_batch.append({
                "bdate": bdate,
                "pid": pid,
                "rvc": rvc,
                "rest": rest,
                "mid": mid,
                "mpid": mp,
                "crid": cr,
                "chk": check_seq,
                "gcnt": gcnt,
                "gross": gross,
                "disc": disc,
                "net": net,
                "tax": tax,
                "svc": svc,
                "grat": grat,
                "other": other,
            })
            if len(sales_batch) >= cfg.batch_size:
                _executemany_sales(cur, sales_batch)
                pending_commits += len(sales_batch)
                sales_batch.clear()
                pending_commits = _maybe_commit(conn, pending_commits, cfg)

        # Reservations per day
        use_occ = (cfg.occ_weekday is not None) or (cfg.occ_weekend is not None)
        if use_occ:
            occ_target = cfg.occ_weekend if bdate.weekday() in (4, 5) else cfg.occ_weekday
            occ_target = occ_target if occ_target is not None else 0.7
            id_to_code = {v: k for k, v in room_type_ids.items()}
            for pid in property_ids:
                by_type = rooms_per_property_by_type.get(pid, {})
                for rt_id, _total_rooms in by_type.items():
                    rec_today = inventory.get((bdate, pid, rt_id))
                    if rec_today is None:
                        continue
                    avail = int(rec_today["avail"])
                    desired = int(round(avail * occ_target))
                    current = int(rec_today["sold"])
                    needed = max(0, desired - current)
                    for _ in range(needed):
                        gid = random.choice(guest_ids)
                        stay_nights = random.choices([1, 2, 3, 4, 5], weights=[50, 25, 15, 7, 3])[0]
                        dep = bdate + timedelta(days=stay_nights)
                        rtype = id_to_code.get(rt_id, "STD")
                        avg_rate = {
                            "STD": random.uniform(120, 180),
                            "DLX": random.uniform(160, 260),
                            "SUITE": random.uniform(350, 600),
                            "PENT": random.uniform(700, 1200),
                        }[rtype]
                        trev = round(avg_rate * stay_nights * random.uniform(0.9, 1.15), 2)
                        mkt = random.choices(MARKET_CODES, weights=[45, 35, 10, 10])[0]
                        resv_batch.append({
                            "pid": pid,
                            "gid": gid,
                            "arr": bdate,
                            "dep": dep,
                            "rtype": rtype,
                            "trev": trev,
                            "mkt": mkt,
                        })
                        reservations_made += 1
                        for n in range(stay_nights):
                            k = (bdate + timedelta(days=n), pid, rt_id)
                            recf = inventory.get(k)
                            if recf is None:
                                continue
                            recf["sold"] += 1.0
                            recf["revenue"] += float(trev) / float(stay_nights)
                        if len(resv_batch) >= cfg.batch_size:
                            _executemany_resv(cur, resv_batch)
                            pending_commits += len(resv_batch)
                            resv_batch.clear()
                            pending_commits = _maybe_commit(conn, pending_commits, cfg)
        else:
            res_count = random.randint(cfg.res_min, cfg.res_max)
            for _ in range(res_count):
                pid = random.choice(property_ids)
                gid = random.choice(guest_ids)
                stay_nights = random.randint(1, 5)
                dep = bdate + timedelta(days=stay_nights)
                rtype = random.choices(ROOM_TYPES, weights=[50, 35, 12, 3])[0]
                avg_rate = {
                    "STD": random.uniform(120, 180),
                    "DLX": random.uniform(160, 260),
                    "SUITE": random.uniform(350, 600),
                    "PENT": random.uniform(700, 1200),
                }[rtype]
                trev = round(avg_rate * stay_nights * mult * random.uniform(0.9, 1.15), 2)
                mkt = random.choices(MARKET_CODES, weights=[45, 35, 10, 10])[0]
                resv_batch.append({
                    "pid": pid,
                    "gid": gid,
                    "arr": bdate,
                    "dep": dep,
                    "rtype": rtype,
                    "trev": trev,
                    "mkt": mkt,
                })
                reservations_made += 1
                rt_id = room_type_ids[rtype]
                for n in range(stay_nights):
                    k = (bdate + timedelta(days=n), pid, rt_id)
                    rec = inventory.get(k)
                    if rec is None:
                        continue
                    rec["sold"] += 1.0
                    rec["revenue"] += float(trev) / float(stay_nights)
                if len(resv_batch) >= cfg.batch_size:
                    _executemany_resv(cur, resv_batch)
                    pending_commits += len(resv_batch)
                    resv_batch.clear()
                    pending_commits = _maybe_commit(conn, pending_commits, cfg)

        # Flush day batches
        if sales_batch:
            _executemany_sales(cur, sales_batch)
            pending_commits += len(sales_batch)
            sales_batch.clear()
        if resv_batch:
            _executemany_resv(cur, resv_batch)
            pending_commits += len(resv_batch)
            resv_batch.clear()
        pending_commits = _maybe_commit(conn, pending_commits, cfg)

        if cfg.progress:
            print(f"{bdate.isoformat()}: sales={sales_count}, reservations={reservations_made}")

    # Flush inventory snapshot rows
    inv_rows: List[dict] = []
    for (bdate, pid, rt_id), rec in inventory.items():
        inv_rows.append({
            "bdate": bdate,
            "pid": pid,
            "rt": rt_id,
            "avail": int(rec["avail"]),
            "ooo": int(rec["ooo"]),
            "sold": int(rec["sold"]),
            "rev": round(rec["revenue"], 2),
        })
        if len(inv_rows) >= cfg.batch_size:
            cur.executemany(
                "INSERT INTO ROOM_INVENTORY_DAILY (BUSINESS_DATE, PROPERTY_ID, ROOM_TYPE_ID, ROOMS_AVAILABLE, ROOMS_OUT_OF_ORDER, ROOMS_SOLD, ROOM_REVENUE) "
                "VALUES (:bdate, :pid, :rt, :avail, :ooo, :sold, :rev)",
                inv_rows,
            )
            inv_rows.clear()
    if inv_rows:
        cur.executemany(
            "INSERT INTO ROOM_INVENTORY_DAILY (BUSINESS_DATE, PROPERTY_ID, ROOM_TYPE_ID, ROOMS_AVAILABLE, ROOMS_OUT_OF_ORDER, ROOMS_SOLD, ROOM_REVENUE) "
            "VALUES (:bdate, :pid, :rt, :avail, :ooo, :sold, :rev)",
            inv_rows,
        )


def run(config: Config) -> int:
    if config.seed is not None:
        random.seed(config.seed)

    cfg = load_config()
    conn: oracledb.Connection | None = None
    try:
        conn = connect(cfg)
        with conn.cursor() as cur:
            if config.reset:
                print("Resetting existing data...")
                _reset_data(cur)

            print("Seeding dimensions...")
            (
                props,
                rvc_map,
                rvc_to_rest,
                menu_ids,
                meal_period_ids,
                check_routing_ids,
                room_type_ids,
                rooms_per_property_by_type,
                guest_ids,
            ) = _seed_dimensions(cur, config)

            print("Generating facts...")
            _generate_facts(
                conn,
                cur,
                config,
                props,
                rvc_map,
                rvc_to_rest,
                menu_ids,
                guest_ids,
                meal_period_ids,
                check_routing_ids,
                room_type_ids,
                rooms_per_property_by_type,
            )

            print("Rebuilding aggregates...")
            # Sales daily
            cur.execute("TRUNCATE TABLE AGG_DAILY_RVC_SALES")
            cur.execute(
                """
                INSERT /*+ APPEND */ INTO AGG_DAILY_RVC_SALES (
                    BUSINESS_DATE, PROPERTY_ID, RESTAURANT_ID, RVC_ID, MEAL_PERIOD_ID,
                    GUEST_CHECKS, GUEST_COUNT, GROSS_AMOUNT, DISCOUNT_AMOUNT, NET_AMOUNT, TAX_AMOUNT, SERVICE_CHARGE_AMOUNT, GRATUITY_AMOUNT, OTHER_CHARGES
                )
                SELECT BUSINESS_DATE, PROPERTY_ID, RESTAURANT_ID, RVC_ID, MEAL_PERIOD_ID,
                       COUNT(*), SUM(GUEST_COUNT),
                       SUM(GROSS_AMOUNT), SUM(DISCOUNT_AMOUNT), SUM(NET_AMOUNT), SUM(TAX_AMOUNT),
                       SUM(SERVICE_CHARGE_AMOUNT), SUM(GRATUITY_AMOUNT), SUM(OTHER_CHARGES)
                  FROM RA_DP_SALES_DTL
                 GROUP BY BUSINESS_DATE, PROPERTY_ID, RESTAURANT_ID, RVC_ID, MEAL_PERIOD_ID
                """
            )
            # Sales monthly
            cur.execute("TRUNCATE TABLE AGG_MONTHLY_RVC_SALES")
            cur.execute(
                """
                INSERT /*+ APPEND */ INTO AGG_MONTHLY_RVC_SALES (
                    MONTH_START, PROPERTY_ID, RESTAURANT_ID, RVC_ID, MEAL_PERIOD_ID,
                    GUEST_CHECKS, GUEST_COUNT, GROSS_AMOUNT, DISCOUNT_AMOUNT, NET_AMOUNT, TAX_AMOUNT, SERVICE_CHARGE_AMOUNT, GRATUITY_AMOUNT, OTHER_CHARGES
                )
                SELECT TRUNC(BUSINESS_DATE, 'MM') AS MONTH_START, PROPERTY_ID, RESTAURANT_ID, RVC_ID, MEAL_PERIOD_ID,
                       COUNT(*), SUM(GUEST_COUNT),
                       SUM(GROSS_AMOUNT), SUM(DISCOUNT_AMOUNT), SUM(NET_AMOUNT), SUM(TAX_AMOUNT),
                       SUM(SERVICE_CHARGE_AMOUNT), SUM(GRATUITY_AMOUNT), SUM(OTHER_CHARGES)
                  FROM RA_DP_SALES_DTL
                 GROUP BY TRUNC(BUSINESS_DATE, 'MM'), PROPERTY_ID, RESTAURANT_ID, RVC_ID, MEAL_PERIOD_ID
                """
            )
            # Reservations daily
            cur.execute("TRUNCATE TABLE AGG_DAILY_RESERVATIONS")
            cur.execute(
                """
                INSERT /*+ APPEND */ INTO AGG_DAILY_RESERVATIONS (
                    BUSINESS_DATE, PROPERTY_ID, RESERVATION_COUNT, TOTAL_REVENUE, AVG_LENGTH_OF_STAY
                )
                SELECT ARRIVAL_DATE AS BUSINESS_DATE, PROPERTY_ID,
                       COUNT(*) AS RESERVATION_COUNT,
                       SUM(TOTAL_REVENUE) AS TOTAL_REVENUE,
                       AVG(DEPARTURE_DATE - ARRIVAL_DATE) AS AVG_LENGTH_OF_STAY
                  FROM REP_RESERVATION_DETAIL
                 GROUP BY ARRIVAL_DATE, PROPERTY_ID
                """
            )
            # Occupancy daily
            cur.execute("TRUNCATE TABLE AGG_DAILY_OCCUPANCY")
            cur.execute(
                """
                INSERT /*+ APPEND */ INTO AGG_DAILY_OCCUPANCY (
                    BUSINESS_DATE, PROPERTY_ID, ROOM_TYPE_ID,
                    ROOMS_AVAILABLE, ROOMS_OUT_OF_ORDER, ROOMS_SOLD,
                    OCCUPANCY_PCT, ADR, REVPAR
                )
                SELECT BUSINESS_DATE, PROPERTY_ID, ROOM_TYPE_ID,
                       SUM(ROOMS_AVAILABLE), SUM(ROOMS_OUT_OF_ORDER), SUM(ROOMS_SOLD),
                       CASE WHEN SUM(ROOMS_AVAILABLE) > 0 THEN ROUND(SUM(ROOMS_SOLD) / SUM(ROOMS_AVAILABLE) * 100, 2) ELSE 0 END AS OCCUPANCY_PCT,
                       CASE WHEN SUM(ROOMS_SOLD) > 0 THEN ROUND(SUM(ROOM_REVENUE) / SUM(ROOMS_SOLD), 2) ELSE 0 END AS ADR,
                       CASE WHEN SUM(ROOMS_AVAILABLE) > 0 THEN ROUND(SUM(ROOM_REVENUE) / SUM(ROOMS_AVAILABLE), 2) ELSE 0 END AS REVPAR
                  FROM ROOM_INVENTORY_DAILY
                 GROUP BY BUSINESS_DATE, PROPERTY_ID, ROOM_TYPE_ID
                """
            )
            # Occupancy monthly
            cur.execute("TRUNCATE TABLE AGG_MONTHLY_OCCUPANCY")
            cur.execute(
                """
                INSERT /*+ APPEND */ INTO AGG_MONTHLY_OCCUPANCY (
                    MONTH_START, PROPERTY_ID, ROOM_TYPE_ID,
                    ROOMS_AVAILABLE, ROOMS_OUT_OF_ORDER, ROOMS_SOLD,
                    OCCUPANCY_PCT, ADR, REVPAR
                )
                SELECT TRUNC(BUSINESS_DATE, 'MM') AS MONTH_START, PROPERTY_ID, ROOM_TYPE_ID,
                       SUM(ROOMS_AVAILABLE), SUM(ROOMS_OUT_OF_ORDER), SUM(ROOMS_SOLD),
                       CASE WHEN SUM(ROOMS_AVAILABLE) > 0 THEN ROUND(SUM(ROOMS_SOLD) / SUM(ROOMS_AVAILABLE) * 100, 2) ELSE 0 END AS OCCUPANCY_PCT,
                       CASE WHEN SUM(ROOMS_SOLD) > 0 THEN ROUND(SUM(ROOM_REVENUE) / SUM(ROOMS_SOLD), 2) ELSE 0 END AS ADR,
                       CASE WHEN SUM(ROOMS_AVAILABLE) > 0 THEN ROUND(SUM(ROOM_REVENUE) / SUM(ROOMS_AVAILABLE), 2) ELSE 0 END AS REVPAR
                  FROM ROOM_INVENTORY_DAILY
                 GROUP BY TRUNC(BUSINESS_DATE, 'MM'), PROPERTY_ID, ROOM_TYPE_ID
                """
            )

        if not config.no_commit:
            conn.commit()
        print("Data generation complete.")
        return 0
    except Exception as e:
        print(f"Error: {e}")
        return 1
    finally:
        if conn:
            conn.close()


def parse_args() -> Config:
    p = argparse.ArgumentParser(description="Generate sample data for Golden Core schema.")
    p.add_argument("--days", type=int, default=30, help="Number of days back to generate (default: 30)")
    p.add_argument("--sales-min", type=int, default=20, help="Min sales per day (default: 20)")
    p.add_argument("--sales-max", type=int, default=40, help="Max sales per day (default: 40)")
    p.add_argument("--res-min", type=int, default=5, help="Min reservations per day (default: 5)")
    p.add_argument("--res-max", type=int, default=10, help="Max reservations per day (default: 10)")
    p.add_argument("--properties", type=int, default=2, help="Number of properties to create (default: 2)")
    p.add_argument("--guests", type=int, default=50, help="Number of guest profiles to create (default: 50)")
    p.add_argument("--reset", action="store_true", help="Truncate/delete existing data before generation")
    p.add_argument("--seed", type=int, help="Random seed for reproducibility")
    p.add_argument("--batch-size", type=int, default=200, help="Batch size for executemany inserts (default: 200)")
    p.add_argument(
        "--commit-interval",
        type=int,
        default=2000,
        help="Commit after approximately this many rows (0 = commit only at end; default: 2000)",
    )
    p.add_argument("--no-commit", action="store_true", help="Do not commit at the end (for testing)")
    p.add_argument("--progress", action="store_true", help="Print per-day progress")
    # New scaling knobs
    p.add_argument("--rooms-min", type=int, default=120, help="Minimum total rooms per property (default: 120)")
    p.add_argument("--rooms-max", type=int, default=240, help="Maximum total rooms per property (default: 240)")
    p.add_argument("--room-mix", type=str, help="Room type mix, e.g. 'STD:0.55,DLX:0.3,SUITE:0.12,PENT:0.03'")
    p.add_argument("--restaurants-min", type=int, default=2, help="Minimum restaurants per property (default: 2)")
    p.add_argument("--restaurants-max", type=int, default=4, help="Maximum restaurants per property (default: 4)")
    p.add_argument("--rvcs-min", type=int, default=2, help="Minimum revenue centers per property (default: 2)")
    p.add_argument("--rvcs-max", type=int, default=5, help="Maximum revenue centers per property (default: 5)")
    p.add_argument("--fb-share", type=float, default=0.6, help="Share of RVCs that are F&B and map to restaurants (0-1, default: 0.6)")
    p.add_argument("--menu-size", type=int, default=0, help="Target menu size (if > built-ins); generated if CSV not provided")
    p.add_argument("--menu-csv", type=str, help="Path to menu CSV with columns: object_number,item_name,major_group,family_group")
    p.add_argument("--occ-weekday", type=float, help="Target weekday occupancy (0-1); enables occupancy-driven reservations")
    p.add_argument("--occ-weekend", type=float, help="Target weekend occupancy (0-1); enables occupancy-driven reservations")
    args = p.parse_args()

    if args.sales_min > args.sales_max:
        args.sales_min, args.sales_max = args.sales_max, args.sales_min
    if args.res_min > args.res_max:
        args.res_min, args.res_max = args.res_max, args.res_min
    if args.rooms_min > args.rooms_max:
        args.rooms_min, args.rooms_max = args.rooms_max, args.rooms_min
    if args.restaurants_min > args.restaurants_max:
        args.restaurants_min, args.restaurants_max = args.restaurants_max, args.restaurants_min
    if args.rvcs_min > args.rvcs_max:
        args.rvcs_min, args.rvcs_max = args.rvcs_max, args.rvcs_min
    room_mix_parsed = _parse_room_mix(args.room_mix) if getattr(args, "room_mix", None) else {"STD": 0.6, "DLX": 0.25, "SUITE": 0.12, "PENT": 0.03}

    return Config(
        days=args.days,
        sales_min=args.sales_min,
        sales_max=args.sales_max,
        res_min=args.res_min,
        res_max=args.res_max,
        properties=args.properties,
        guests=args.guests,
        reset=args.reset,
        seed=args.seed,
        batch_size=args.batch_size,
        commit_interval=args.commit_interval,
        no_commit=args.no_commit,
        progress=args.progress,
        rooms_min=args.rooms_min,
        rooms_max=args.rooms_max,
        room_mix=room_mix_parsed,
        restaurants_min=args.restaurants_min,
        restaurants_max=args.restaurants_max,
        rvcs_min=args.rvcs_min,
        rvcs_max=args.rvcs_max,
        fb_share=args.fb_share,
        menu_size=args.menu_size,
        menu_csv=args.menu_csv,
        occ_weekday=args.occ_weekday,
        occ_weekend=args.occ_weekend,
    )


if __name__ == "__main__":
    cfg = parse_args()
    raise SystemExit(run(cfg))
