"""
KDAPT supply-planning engine.

Reads the Sage-style ERP tables (schema `sage`) plus the editable parameters in
`kdapt_plan.planning_parameter`, and writes the planning outputs back into
schema `kdapt_plan`:

  planning_run            one row per run (parameters snapshot, timings)
  sales_history_weekly    actual demand per SKU per week (from sales orders)
  demand_forecast         weekly forecast per SKU for the planning horizon (+80% range)
  projected_stock         week-by-week stock projection per SKU
  sku_plan                one row per SKU: stock position, cover, safety stock,
                          reorder point, stockout week, status, forecast accuracy
  order_recommendation    what to order, how much, by when, from which factory
  supplier_option_score   every (SKU, factory) option with its component scores
  supplier_scorecard      factory-level performance and risk
  risk_flag               red flags with severity and plain-English message

Forecast: group-level week-of-year seasonality x per-SKU damped Holt level/trend,
fitted on deseasonalised weekly demand; demand is consumed against open sales
orders (max of forecast and committed). Backtest: refit on all but the last 13
weeks and score WAPE on 4-week buckets of the hold-out.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import time
from dataclasses import dataclass

import warnings

import numpy as np
import pandas as pd
from scipy.stats import norm

# psycopg2 connections work fine with read_sql_query; silence pandas' SQLAlchemy nudge
warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

HOLDOUT_WEEKS = 13
ALPHA, BETA, PHI = 0.25, 0.05, 0.90
MATERIAL_STATUS_SCORE = {"OK": 1.0, "Low": 0.6, "Critical": 0.15}


def monday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


@dataclass
class PlanResult:
    run_id: int
    sku_count: int
    seconds: float
    timings: dict
    status_counts: dict
    flag_counts: dict


# ─────────────────────────────────────────────────────────────────────────────
# Load
# ─────────────────────────────────────────────────────────────────────────────
def load_inputs(conn) -> dict[str, pd.DataFrame]:
    q = {
        "params": "SELECT parameter_name, parameter_value FROM kdapt_plan.planning_parameter",
        "items": """SELECT i.item_id, i.item_code, i.item_name, i.lifecycle_status, i.abc_class,
                           i.standard_cost_gbp::float AS cost, i.selling_price_gbp::float AS price,
                           i.carton_quantity, i.launch_date, g.code AS group_code, g.name AS group_name
                    FROM sage.stock_item i JOIN sage.product_group g USING (product_group_id)
                    ORDER BY i.item_id""",
        # one row per SKU: week offsets from the first sales week + units (compact over a slow link)
        "sales": """WITH s AS (SELECT l.item_id, date_trunc('week', o.document_date)::date AS wk,
                                      sum(l.quantity_ordered)::int AS units
                               FROM sage.sop_order_line l JOIN sage.sop_order o USING (sop_order_id)
                               WHERE l.line_status = 'Despatched' GROUP BY 1, 2),
                         f AS (SELECT min(wk) AS first_wk FROM s)
                    SELECT s.item_id, f.first_wk AS first_week,
                           array_agg((s.wk - f.first_wk) / 7 ORDER BY s.wk) AS week_offsets,
                           array_agg(s.units ORDER BY s.wk) AS units
                    FROM s, f GROUP BY s.item_id, f.first_wk""",
        "committed": """SELECT item_id, date_trunc('week', promised_delivery_date)::date AS week_start,
                               sum(quantity_ordered - quantity_despatched)::float AS units
                        FROM sage.sop_order_line WHERE line_status = 'Open' GROUP BY 1, 2""",
        "stock": """SELECT item_id, sum(quantity_on_hand)::float AS on_hand,
                           sum(quantity_allocated)::float AS allocated, sum(reorder_level)::float AS sage_reorder_level
                    FROM sage.warehouse_item GROUP BY 1""",
        "open_po": """SELECT l.pop_order_line_id, l.item_id, o.supplier_id, l.shipment_id, l.line_status,
                             (l.quantity_ordered - l.quantity_received)::float AS qty,
                             l.unit_buying_price_gbp::float AS price, l.expected_arrival_date,
                             l.promised_arrival_date, o.document_no
                      FROM sage.pop_order_line l JOIN sage.pop_order o USING (pop_order_id)
                      WHERE l.line_status NOT IN ('Received', 'Cancelled')
                        AND l.quantity_ordered > l.quantity_received""",
        "item_supplier": """SELECT s.item_id, s.supplier_id, s.unit_price_gbp::float AS unit_price,
                                   s.minimum_order_quantity AS moq, s.total_lead_time_days AS lead_days,
                                   s.is_preferred
                            FROM sage.stock_item_supplier s""",
        "suppliers": """SELECT supplier_id, supplier_account_number, supplier_name, country,
                               monthly_capacity_units FROM sage.pl_supplier_account""",
        # factory delivery performance, aggregated in the database (raw receipts are ~2 MB over a
        # slow link). Lateness = receipt date - promised arrival - 2 days port-to-DC haulage.
        "supplier_perf": """
            WITH p AS (SELECT
                         max(parameter_value) FILTER (WHERE parameter_name = 'on_time_tolerance_days') AS tol,
                         to_date(max(parameter_value) FILTER (WHERE parameter_name = 'as_of_date_yyyymmdd')
                                 ::int::text, 'YYYYMMDD') AS as_of
                       FROM kdapt_plan.planning_parameter),
                 r AS (SELECT o.supplier_id, (r.receipt_date - l.promised_arrival_date) - 2 AS late_days,
                              p.as_of - r.receipt_date AS age_days, p.tol,
                              r.quantity_received::float AS qty, r.quantity_rejected::float AS rejected
                       FROM sage.pop_receipt r JOIN sage.pop_order_line l USING (pop_order_line_id)
                       JOIN sage.pop_order o USING (pop_order_id), p)
            SELECT supplier_id,
                   100.0 * avg((late_days <= tol)::int) FILTER (WHERE age_days <= 365)                  AS on_time_pct_12m,
                   100.0 * avg((late_days <= tol)::int) FILTER (WHERE age_days <= 182)                  AS on_time_pct_recent_26w,
                   100.0 * avg((late_days <= tol)::int) FILTER (WHERE age_days > 182 AND age_days <= 547) AS on_time_pct_prior,
                   count(*) FILTER (WHERE age_days <= 182)                                               AS recent_receipts,
                   avg(late_days) FILTER (WHERE age_days <= 365 AND late_days > tol)                    AS avg_days_late_when_late,
                   100.0 * sum(rejected) FILTER (WHERE age_days <= 365)
                         / nullif(sum(qty) FILTER (WHERE age_days <= 365), 0)                            AS reject_rate_pct_12m
            FROM r GROUP BY supplier_id""",
        "shipments": """SELECT shipment_id, container_number, vessel_name, supplier_id, shipment_status,
                               original_eta, current_eta, delay_days, delay_reason
                        FROM sage.pop_shipment WHERE shipment_status <> 'Delivered'""",
        "item_material": """SELECT m.item_id, m.material_id, rm.name AS material_name
                            FROM sage.stock_item_material m JOIN sage.raw_material rm USING (material_id)""",
        "supplier_material": """SELECT supplier_id, material_id, stock_status, weeks_of_cover::float AS weeks_of_cover
                                FROM sage.supplier_material_stock""",
        "material_price": """SELECT p.material_id, rm.name AS material_name, p.price_month, p.price_index::float AS idx
                             FROM sage.raw_material_price p JOIN sage.raw_material rm USING (material_id)""",
    }
    cols = [f"(SELECT coalesce(json_agg(t), '[]'::json) FROM ({sql}) t) AS \"{k}\"" for k, sql in q.items()]
    with conn.cursor() as cur:
        cur.execute("SELECT " + ", ".join(cols))
        row = dict(zip([d[0] for d in cur.description], cur.fetchone()))
    out = {k: pd.DataFrame(v) for k, v in row.items()}
    for frame, columns in DATE_COLUMNS.items():
        for c in columns:
            if c in out[frame]:
                out[frame][c] = pd.to_datetime(out[frame][c]).dt.date
    return out


# JSON carries dates as strings; these input columns are used as datetime.date
DATE_COLUMNS = {
    "items": ["launch_date"], "sales": ["first_week"], "committed": ["week_start"],
    "open_po": ["expected_arrival_date", "promised_arrival_date"],
    "shipments": ["original_eta", "current_eta"], "material_price": ["price_month"],
}


# ─────────────────────────────────────────────────────────────────────────────
# Forecast
# ─────────────────────────────────────────────────────────────────────────────
def woy(dates) -> np.ndarray:
    return np.minimum(np.array([d.isocalendar()[1] for d in dates]), 52)


def seasonal_indices(Y: np.ndarray, weeks: list, groups: np.ndarray) -> dict[str, np.ndarray]:
    """Group-level week-of-year index (52 values, mean 1), circularly smoothed."""
    w = woy(weeks)
    out = {}
    for g in np.unique(groups):
        tot = Y[groups == g].sum(axis=0)
        si = np.ones(52)
        for k in range(1, 53):
            sel = tot[w == k]
            si[k - 1] = sel.mean() if len(sel) else np.nan
        si = np.nan_to_num(si, nan=np.nanmean(si))
        si = (np.roll(si, 1) + 2 * si + np.roll(si, -1)) / 4  # smooth
        si = np.maximum(si / si.mean(), 0.02)
        out[g] = si
    return out


def holt_fit(D: np.ndarray, active_from: np.ndarray):
    """Damped Holt on deseasonalised series D (n x T); returns level, trend, residual std."""
    n, T = D.shape
    level = np.zeros(n)
    trend = np.zeros(n)
    started = np.zeros(n, dtype=bool)
    errs = np.full((n, T), np.nan)
    for t in range(T):
        x = D[:, t]
        live = t >= active_from
        init = live & ~started
        level[init] = np.where(np.isfinite(x[init]), x[init], 0)
        started |= init
        upd = live & ~init
        pred = level + PHI * trend
        errs[upd, t] = x[upd] - pred[upd]
        new_level = ALPHA * x + (1 - ALPHA) * pred
        new_trend = BETA * (new_level - level) + (1 - BETA) * PHI * trend
        level = np.where(upd, new_level, level)
        trend = np.where(upd, new_trend, trend)
    recent = errs[:, -26:]
    with warnings.catch_warnings():  # SKUs with no recent errors (new / dormant) -> sigma 0
        warnings.simplefilter("ignore", RuntimeWarning)
        sigma = np.nanstd(recent, axis=1)
    return level, trend, np.nan_to_num(sigma, nan=0.0)


def forecast(Y: np.ndarray, hist_weeks: list, fut_weeks: list, groups: np.ndarray, active_from: np.ndarray):
    si = seasonal_indices(Y, hist_weeks, groups)
    hw, fw = woy(hist_weeks), woy(fut_weeks)
    S_hist = np.vstack([si[g][hw - 1] for g in groups])
    S_fut = np.vstack([si[g][fw - 1] for g in groups])
    D = Y / S_hist
    level, trend, sigma = holt_fit(D, active_from)
    h = np.arange(1, len(fut_weeks) + 1)
    damp = np.cumsum(PHI ** h)
    base = np.maximum(level[:, None] + trend[:, None] * damp[None, :], 0)
    fc = base * S_fut
    spread = sigma[:, None] * S_fut * np.sqrt(1 + 0.08 * h)[None, :]
    return fc, np.maximum(fc - 1.2816 * spread, 0), fc + 1.2816 * spread, sigma, S_fut


def backtest_wape(Y, hist_weeks, groups, active_from) -> np.ndarray:
    T = Y.shape[1]
    tr = T - HOLDOUT_WEEKS
    fc, *_ = forecast(Y[:, :tr], hist_weeks[:tr], hist_weeks[tr:], groups, np.minimum(active_from, tr - 1))
    # score on 4-week buckets (the usual monthly SKU-accuracy view) - weekly SKU noise
    # is not something a purchasing decision acts on
    b = HOLDOUT_WEEKS // 4 * 4
    act = Y[:, tr: tr + b].reshape(Y.shape[0], -1, 4).sum(axis=2)
    pred = fc[:, :b].reshape(Y.shape[0], -1, 4).sum(axis=2)
    denom = act.sum(axis=1)
    return np.where(denom > 0, np.abs(pred - act).sum(axis=1) / np.maximum(denom, 1e-9), np.nan)


# ─────────────────────────────────────────────────────────────────────────────
# Plan
# ─────────────────────────────────────────────────────────────────────────────
def run_plan(conn, triggered_by: str = "cli") -> PlanResult:
    t0 = time.time()
    timings = {}
    inp = load_inputs(conn)
    timings["load_inputs"] = round(time.time() - t0, 1)
    P = dict(zip(inp["params"].parameter_name, inp["params"].parameter_value.astype(float)))
    as_of = dt.datetime.strptime(str(int(P.get("as_of_date_yyyymmdd", int(dt.date.today().strftime("%Y%m%d"))))),
                                 "%Y%m%d").date()
    cur_week = monday(as_of)
    H = int(P["planning_horizon_weeks"])
    R = P["review_period_weeks"]
    z = float(norm.ppf(min(max(P["service_level"], 0.5), 0.999)))
    cover_w = int(P["order_cover_weeks"])

    items = inp["items"].reset_index(drop=True)
    n = len(items)
    idx_of = {iid: k for k, iid in enumerate(items.item_id)}
    groups = items.group_code.to_numpy()

    # weekly history matrix (complete weeks only)
    sales = inp["sales"]
    first = sales.first_week.iloc[0]
    hist_weeks = list(pd.date_range(first, cur_week - dt.timedelta(days=7), freq="7D").date)
    Y = np.zeros((n, len(hist_weeks)))
    for r in sales.itertuples(index=False):
        offs = np.asarray(r.week_offsets, dtype=int)
        keep = offs < len(hist_weeks)  # complete weeks only (drop the current partial week)
        Y[idx_of[r.item_id], offs[keep]] = np.asarray(r.units, dtype=float)[keep]
    launch_w = np.array([max(0, (monday(d) - first).days // 7) for d in items.launch_date])
    fut_weeks = [cur_week + dt.timedelta(days=7 * i) for i in range(H)]

    fc, lo80, hi80, sigma, S_fut = forecast(Y, hist_weeks, fut_weeks, groups, launch_w)
    wape = backtest_wape(Y, hist_weeks, groups, launch_w)
    disc = (items.lifecycle_status == "Discontinued").to_numpy()
    fc[disc] = lo80[disc] = hi80[disc] = 0.0

    committed = np.zeros((n, H))
    for r in inp["committed"].itertuples(index=False):
        k = (r.week_start - cur_week).days // 7
        if r.item_id in idx_of:
            committed[idx_of[r.item_id], min(max(k, 0), H - 1)] += r.units
    demand = np.maximum(fc, committed)

    stock = inp["stock"].set_index("item_id").reindex(items.item_id).fillna(0)
    on_hand = stock.on_hand.to_numpy()

    # inbound by expected arrival week (past-due arrivals land in week 0)
    po = inp["open_po"].copy()
    po["w"] = [min(max((monday(d) - cur_week).days // 7, 0), H - 1) for d in po.expected_arrival_date]
    inbound = np.zeros((n, H))
    for r in po.itertuples(index=False):
        inbound[idx_of[r.item_id], r.w] += r.qty
    in_transit_mask = po.line_status.isin(["Shipped", "At Port"])
    in_transit = po[in_transit_mask].groupby("item_id").qty.sum().reindex(items.item_id).fillna(0).to_numpy()
    on_order = po[~in_transit_mask].groupby("item_id").qty.sum().reindex(items.item_id).fillna(0).to_numpy()
    open_po_value = (po.qty * po.price).groupby(po.item_id).sum().reindex(items.item_id).fillna(0).to_numpy()

    # stock projection (backorders carried as negative stock)
    closing = on_hand[:, None] + np.cumsum(inbound - demand, axis=1)
    opening = np.hstack([on_hand[:, None], closing[:, :-1]])

    # lead time from the preferred factory
    isup = inp["item_supplier"]
    pref = isup[isup.is_preferred].set_index("item_id").reindex(items.item_id)
    lt_w = (pref.lead_days.fillna(70).to_numpy() / 7.0)
    min_lt_w = isup.groupby("item_id").lead_days.min().reindex(items.item_id).fillna(70).to_numpy() / 7.0
    lt_r = np.ceil(lt_w + R).astype(int)
    # sigma is on deseasonalised demand: scale by the seasonal index over each SKU's lead time + review window
    season_over_lt = np.array([S_fut[k, : max(1, lt_r[k])].mean() for k in range(n)])
    safety = np.ceil(z * sigma * season_over_lt * np.sqrt(lt_w + R))
    safety[disc] = 0
    reorder_point = np.array([demand[k, : lt_r[k]].sum() for k in range(n)]) + safety

    avg13 = demand[:, :13].mean(axis=1)
    position = on_hand + in_transit + on_order
    woc = np.where(avg13 > 0.05, position / np.maximum(avg13, 1e-9), 999.0)
    woc_on_hand = np.where(avg13 > 0.05, on_hand / np.maximum(avg13, 1e-9), 999.0)

    below_ss = closing < safety[:, None]
    stockout = closing < 0
    first_below = np.where(below_ss.any(axis=1), below_ss.argmax(axis=1), -1)
    first_out = np.where(stockout.any(axis=1), stockout.argmax(axis=1), -1)
    shortage_units = np.maximum(0, -closing.min(axis=1))  # deepest projected backorder
    earliest_new_arrival_w = np.ceil(min_lt_w).astype(int)

    # ── supplier performance ────────────────────────────────────────────────
    # recent = 26 weeks vs the prior year: a 13-week window holds only ~13 sailings, too noisy for a trend
    sup = inp["suppliers"].set_index("supplier_id")
    perf = inp["supplier_perf"].set_index("supplier_id").reindex(sup.index).astype(float)
    perf = perf.fillna({"on_time_pct_12m": 85, "on_time_pct_recent_26w": 85, "on_time_pct_prior": 85,
                        "avg_days_late_when_late": 0, "reject_rate_pct_12m": 1.5})
    perf["blended_on_time"] = 0.5 * perf.on_time_pct_recent_26w + 0.5 * perf.on_time_pct_12m

    sm = inp["supplier_material"]
    im = inp["item_material"]
    mp = inp["material_price"].sort_values("price_month")
    rise3 = mp.groupby("material_id").idx.apply(lambda s: (s.iloc[-1] / s.iloc[-4] - 1) * 100 if len(s) >= 4 else 0)

    # capacity: open units due in the next 13 weeks vs 3 months of capacity
    po13 = po[po.w < 13].groupby("supplier_id").qty.sum()
    perf["capacity_utilisation_pct"] = (po13 / (sup.monthly_capacity_units * 3) * 100).reindex(perf.index).fillna(0)

    # ── option scores for every (SKU, factory) ──────────────────────────────
    opts = isup.copy()
    opts["k"] = opts.item_id.map(idx_of)
    opts["min_price"] = opts.groupby("item_id").unit_price.transform("min")
    opts["min_lead"] = opts.groupby("item_id").lead_days.transform("min")
    opts["price_score"] = opts.min_price / opts.unit_price
    opts["lead_time_score"] = opts.min_lead / opts.lead_days
    opts["on_time_score"] = opts.supplier_id.map(perf.blended_on_time) / 100
    opts["quality_score"] = (1 - np.minimum(1, opts.supplier_id.map(perf.reject_rate_pct_12m) / 5)).clip(0, 1)
    mat_join = im.merge(sm, on="material_id", how="left")
    mat_score = (mat_join.assign(s=mat_join.stock_status.map(MATERIAL_STATUS_SCORE).fillna(0.8))
                 .groupby(["item_id", "supplier_id"]).s.min())
    opts["material_score"] = [mat_score.get((a, b), 0.8) for a, b in zip(opts.item_id, opts.supplier_id)]
    wsum = sum(P[f"weight_{k}"] for k in ("price", "lead_time", "on_time", "quality", "material"))
    opts["weighted_score"] = sum(P[f"weight_{k}"] * opts[f"{k}_score"]
                                 for k in ("price", "lead_time", "on_time", "quality", "material")) / wsum
    need_w = np.where(first_below >= 0, first_below, H)
    opts["arrival_week"] = np.ceil(opts.lead_days / 7).astype(int)
    opts["weeks_late_vs_need"] = np.maximum(0, opts.arrival_week - need_w[opts.k])
    opts["can_meet_need_date"] = opts.weeks_late_vs_need == 0
    cap = opts.supplier_id.map(perf.capacity_utilisation_pct)
    opts["total_score"] = (opts.weighted_score * (1 - np.minimum(0.5, 0.08 * opts.weeks_late_vs_need))
                           * np.where(cap > 90, 0.9, 1.0) * 100).round(1)
    opts["rank"] = opts.groupby("item_id").total_score.rank(ascending=False, method="first").astype(int)

    # ── order recommendations ───────────────────────────────────────────────
    best = opts[opts["rank"] == 1].set_index("item_id")
    alt = opts[opts["rank"] == 2].set_index("item_id")
    pref_sup = isup[isup.is_preferred].set_index("item_id").supplier_id
    recs = []
    for k, iid in enumerate(items.item_id):
        if disc[k] or first_below[k] < 0:
            continue
        b = best.loc[iid]
        w_need = int(first_below[k])
        w_end = min(w_need + cover_w - 1, H - 1)
        qty = max(0.0, safety[k] - closing[k, w_end])
        carton = int(items.carton_quantity[k])
        qty = max(qty, float(b.moq))
        qty = int(np.ceil(qty / carton) * carton)
        need_by = fut_weeks[w_need]
        order_by = need_by - dt.timedelta(days=int(b.lead_days))
        days_late = (as_of - order_by).days
        if days_late > 0:
            urgency = "Expedite"
            action = (f"Order now and expedite - the normal lead time is {int(b.lead_days)} days, so the order is "
                      f"already {days_late} days late for the {need_by:%d %b} need date.")
        elif (order_by - as_of).days <= 7:
            urgency, action = "Order this week", f"Place the order by {order_by:%d %b}."
        elif (order_by - as_of).days <= 14:
            urgency, action = "Order within 2 weeks", f"Place the order by {order_by:%d %b}."
        else:
            urgency, action = "Planned", f"Plan the order for {order_by:%d %b}."
        a = alt.loc[iid] if iid in alt.index else None
        recs.append(dict(
            item_id=iid, recommended_qty=qty, need_by_date=need_by, order_by_date=order_by,
            days_until_order_by=(order_by - as_of).days,
            urgency=urgency, recommended_supplier_id=int(b.supplier_id),
            preferred_supplier_id=int(pref_sup.get(iid, b.supplier_id)),
            switch_from_preferred=bool(int(pref_sup.get(iid, b.supplier_id)) != int(b.supplier_id)),
            unit_price_gbp=round(float(b.unit_price), 2), estimated_cost_gbp=round(float(b.unit_price) * qty, 2),
            lead_time_days=int(b.lead_days), supplier_score=float(b.total_score),
            alternative_supplier_id=int(a.supplier_id) if a is not None else None,
            alternative_score=float(a.total_score) if a is not None else None,
            action=action))
    rec_df = pd.DataFrame(recs)

    # ── SKU status ──────────────────────────────────────────────────────────
    status = np.full(n, "Healthy", dtype=object)
    urg = rec_df.set_index("item_id").urgency.reindex(items.item_id).to_numpy() if len(rec_df) else np.full(n, None)
    for k in range(n):
        if disc[k]:
            status[k] = "Discontinued"
        elif first_out[k] >= 0 and first_out[k] < earliest_new_arrival_w[k]:
            status[k] = "Critical"  # runs out before any new order could land
        elif urg[k] == "Expedite":
            status[k] = "At Risk"  # order is already overdue for its need date
        elif urg[k] in ("Order this week", "Order within 2 weeks"):
            status[k] = "Order Now"
        elif woc_on_hand[k] > P["excess_cover_weeks"]:
            status[k] = "Excess"  # stock physically on the shelf, not the planned pipeline
    stock_value = on_hand * items.cost.to_numpy()

    def wk(i):
        return fut_weeks[i] if i >= 0 else None

    next_eta = po.groupby("item_id").expected_arrival_date.min().reindex(items.item_id).to_numpy()
    sku_plan = pd.DataFrame(dict(
        item_id=items.item_id, item_code=items.item_code, item_name=items.item_name,
        product_group=items.group_name, abc_class=items.abc_class, lifecycle_status=items.lifecycle_status,
        on_hand_units=on_hand.astype(int), allocated_units=stock.allocated.to_numpy().astype(int),
        in_transit_units=in_transit.astype(int), on_order_units=on_order.astype(int),
        stock_value_gbp=stock_value.round(2), open_po_value_gbp=open_po_value.round(2),
        avg_weekly_demand_next_13w=avg13.round(1), forecast_next_4w=fc[:, :4].sum(axis=1).round(0),
        forecast_next_13w=fc[:, :13].sum(axis=1).round(0), forecast_horizon_total=fc.sum(axis=1).round(0),
        weeks_of_cover=np.minimum(woc, 999).round(1), weeks_of_cover_on_hand=np.minimum(woc_on_hand, 999).round(1),
        safety_stock_units=safety.astype(int), reorder_point_units=reorder_point.round(0).astype(int),
        sage_reorder_level=stock.sage_reorder_level.to_numpy().astype(int),
        lead_time_weeks=lt_w.round(1),
        first_below_safety_week=[wk(i) for i in first_below], projected_stockout_week=[wk(i) for i in first_out],
        weeks_until_stockout=pd.array([int(i) if i >= 0 else None for i in first_out], dtype="Int64"),
        max_shortage_units=shortage_units.round(0).astype(int),
        next_inbound_eta=next_eta, plan_status=status,
        forecast_wape_pct=np.round(wape * 100, 1),
    ))
    sku_plan["sage_reorder_would_trigger"] = sku_plan.on_hand_units <= sku_plan.sage_reorder_level

    # ── supplier scorecard ──────────────────────────────────────────────────
    delayed = inp["shipments"][inp["shipments"].delay_days >= P["late_shipment_days"]]
    worst_mat = sm.assign(s=sm.stock_status.map(MATERIAL_STATUS_SCORE)).sort_values("s").groupby("supplier_id").first()
    po_val = (po.qty * po.price).groupby(po.supplier_id).sum()
    transit_val = (po[in_transit_mask].qty * po[in_transit_mask].price).groupby(po[in_transit_mask].supplier_id).sum()
    sc = perf.join(sup)
    sc["open_po_value_gbp"] = po_val.reindex(sc.index).fillna(0).round(2)
    sc["in_transit_value_gbp"] = transit_val.reindex(sc.index).fillna(0).round(2)
    sc["delayed_shipments"] = delayed.groupby("supplier_id").size().reindex(sc.index).fillna(0).astype(int)
    sc["worst_material_status"] = worst_mat.stock_status.reindex(sc.index).fillna("OK")
    sc["skus_supplied"] = isup.groupby("supplier_id").item_id.nunique().reindex(sc.index).fillna(0).astype(int)
    sc["skus_preferred"] = isup[isup.is_preferred].groupby("supplier_id").item_id.nunique().reindex(sc.index).fillna(0).astype(int)
    sc["on_time_change_pts"] = (sc.on_time_pct_recent_26w - sc.on_time_pct_prior).round(1)
    sc["overall_score"] = (100 * (0.5 * sc.blended_on_time / 100
                                  + 0.3 * (1 - np.minimum(1, sc.reject_rate_pct_12m / 5))
                                  + 0.2 * sc.worst_material_status.map(MATERIAL_STATUS_SCORE))).round(1)
    sc["risk_level"] = np.where((sc.on_time_change_pts <= -P["supplier_decline_points"])
                                | (sc.worst_material_status == "Critical"), "High",
                                np.where((sc.delayed_shipments > 0) | (sc.worst_material_status == "Low")
                                         | (sc.on_time_pct_12m < 85), "Medium", "Low"))
    sc["recent_receipts"] = sc.recent_receipts.fillna(0).astype(int)
    sc.loc[sc.recent_receipts < 10, "risk_level"] = np.where(
        sc.loc[sc.recent_receipts < 10, "worst_material_status"] == "Critical", "High",
        sc.loc[sc.recent_receipts < 10, "risk_level"].replace({"High": "Medium"}))
    scorecard = sc.reset_index()[[
        "supplier_id", "supplier_account_number", "supplier_name", "country", "skus_supplied", "skus_preferred",
        "recent_receipts",
        "on_time_pct_12m", "on_time_pct_recent_26w", "on_time_change_pts", "avg_days_late_when_late",
        "reject_rate_pct_12m", "capacity_utilisation_pct", "worst_material_status", "open_po_value_gbp",
        "in_transit_value_gbp", "delayed_shipments", "overall_score", "risk_level"]].round(
        {"on_time_pct_12m": 1, "on_time_pct_recent_26w": 1, "avg_days_late_when_late": 1,
         "reject_rate_pct_12m": 2, "capacity_utilisation_pct": 1})

    # ── risk flags ──────────────────────────────────────────────────────────
    flags = []
    name_of = dict(zip(items.item_id, items.item_code + " " + items.item_name))
    sup_name = sup.supplier_name.to_dict()

    def flag(ftype, sev, msg, item_id=None, supplier_id=None, shipment_id=None, value=None):
        flags.append(dict(flag_type=ftype, severity=sev, message=msg, item_id=item_id, supplier_id=supplier_id,
                          shipment_id=shipment_id, value_at_risk_gbp=None if value is None else round(float(value), 2)))

    sp = sku_plan.set_index("item_id")
    for k, iid in enumerate(items.item_id):
        r = sp.loc[iid]
        if r.plan_status == "Critical":
            flag("STOCKOUT_RISK", "High",
                 f"{name_of[iid]} is projected to run out in the week of {r.projected_stockout_week:%d %b}, before any "
                 f"new order could arrive (fastest lead time {min_lt_w[k]:.0f} weeks). Shortfall up to "
                 f"{int(r.max_shortage_units):,} units.", item_id=iid,
                 value=r.max_shortage_units * items.price[k])
        if r.plan_status in ("Critical", "At Risk") and not r.sage_reorder_would_trigger:
            flag("SAGE_REORDER_MISSED", "Medium",
                 f"{name_of[iid]}: on hand ({int(r.on_hand_units):,}) is above the static Sage reorder level "
                 f"({int(r.sage_reorder_level):,}), so Sage raises no alert, but the forecast projects a shortage.",
                 item_id=iid)
        if r.plan_status == "Excess":
            flag("EXCESS_STOCK", "Low",
                 f"{name_of[iid]} has {r.weeks_of_cover_on_hand:.0f} weeks of stock on hand "
                 f"(threshold {P['excess_cover_weeks']:.0f}); "
                 f"£{r.stock_value_gbp:,.0f} tied up in stock.", item_id=iid, value=r.stock_value_gbp)
        if r.lifecycle_status == "Discontinued" and (r.on_order_units + r.in_transit_units) > 0:
            flag("DISCONTINUED_ON_ORDER", "Medium",
                 f"{name_of[iid]} is discontinued but still has {int(r.on_order_units + r.in_transit_units):,} "
                 f"units on order (£{r.open_po_value_gbp:,.0f}).", item_id=iid, value=r.open_po_value_gbp)
    for r in rec_df[rec_df.urgency == "Expedite"].itertuples() if len(rec_df) else []:
        flag("REORDER_OVERDUE", "High",
             f"{name_of[r.item_id]}: the order should have been placed by {r.order_by_date:%d %b} to arrive by "
             f"{r.need_by_date:%d %b}. Recommended: {r.recommended_qty:,} units from {sup_name[r.recommended_supplier_id]}.",
             item_id=r.item_id, supplier_id=r.recommended_supplier_id, value=r.estimated_cost_gbp)
    n_sup = isup.groupby("item_id").supplier_id.nunique()
    for iid in items[(items.abc_class == "A") & ~disc].item_id:
        if n_sup.get(iid, 0) == 1:
            flag("SINGLE_SOURCE", "Medium",
                 f"{name_of[iid]} is an A-class SKU with only one approved factory "
                 f"({sup_name[int(pref_sup.get(iid))]}).", item_id=iid, supplier_id=int(pref_sup.get(iid)))
    po_ship = po.dropna(subset=["shipment_id"])
    for s in delayed.itertuples():
        lines = po_ship[po_ship.shipment_id == s.shipment_id]
        skus = lines.item_id.unique()
        hit = [i for i in skus if sp.loc[i].plan_status in ("Critical", "At Risk")]
        sev = "High" if hit else "Medium"
        flag("SHIPMENT_DELAYED", sev,
             f"Container {s.container_number} ({s.vessel_name}) from {sup_name[s.supplier_id]} is {s.delay_days} days "
             f"late ({s.delay_reason}); new ETA {s.current_eta:%d %b}. Carries {len(skus)} SKUs"
             + (f", {len(hit)} of them now at risk of stockout." if hit else "."),
             supplier_id=int(s.supplier_id), shipment_id=int(s.shipment_id),
             value=(lines.qty * lines.price).sum())
    for r in scorecard.itertuples():
        if r.on_time_change_pts <= -P["supplier_decline_points"] and r.recent_receipts >= 10:
            flag("SUPPLIER_ON_TIME_DECLINE", "High",
                 f"{r.supplier_name}: on-time delivery fell to {r.on_time_pct_recent_26w:.0f}% in the last 26 weeks "
                 f"({r.on_time_change_pts:+.0f} pts vs the prior year). Preferred factory for {r.skus_preferred} SKUs.",
                 supplier_id=r.supplier_id, value=r.open_po_value_gbp)
    for r in sm[sm.stock_status != "OK"].itertuples():
        open_val = po_val.get(r.supplier_id, 0)
        mname = inp["material_price"].drop_duplicates("material_id").set_index("material_id").material_name.get(r.material_id)
        flag("SUPPLIER_MATERIAL_SHORTAGE", "High" if r.stock_status == "Critical" else "Medium",
             f"{sup_name[r.supplier_id]} has {r.stock_status.lower()} {mname} stock ({r.weeks_of_cover:.1f} weeks of "
             f"cover); £{open_val:,.0f} of open orders depend on this factory.", supplier_id=int(r.supplier_id),
             value=open_val)
    names = inp["material_price"].drop_duplicates("material_id").set_index("material_id").material_name
    for mid, rise in rise3.items():
        if rise >= P["material_price_rise_pct"]:
            affected = im[im.material_id == mid].item_id.unique()
            spend = sp.loc[affected].forecast_next_13w.mul(items.set_index("item_id").cost.loc[affected]).sum()
            flag("MATERIAL_PRICE_RISE", "Medium",
                 f"{names[mid]} prices are up {rise:.0f}% over 3 months; {len(affected)} SKUs use it "
                 f"(~£{spend:,.0f} of purchases over the next 13 weeks at current cost).", value=spend)
    flag_df = pd.DataFrame(flags)
    flag_df.insert(0, "flag_id", np.arange(1, len(flag_df) + 1))
    flag_df["detected_on"] = as_of

    # ── long tables ─────────────────────────────────────────────────────────
    fw = np.array(fut_weeks, dtype=object)
    long = lambda arr: arr.reshape(-1)  # noqa: E731
    rep_items = np.repeat(items.item_id.to_numpy(), H)
    rep_weeks = np.tile(fw, n)
    fc_df = pd.DataFrame(dict(item_id=rep_items, week_start=rep_weeks, forecast_units=long(fc).round(1),
                              lower_80_units=long(lo80).round(1), upper_80_units=long(hi80).round(1),
                              committed_units=long(committed).round(0), planned_demand_units=long(demand).round(1)))
    proj_df = pd.DataFrame(dict(item_id=rep_items, week_start=rep_weeks, opening_units=long(opening).round(0),
                                inbound_units=long(inbound).round(0), demand_units=long(demand).round(0),
                                closing_units=long(closing).round(0), safety_stock_units=np.repeat(safety, H),
                                is_below_safety=long(below_ss), is_stockout=long(stockout)))
    hist_mask = Y > 0
    hi, ht = np.nonzero(hist_mask)
    hist_df = pd.DataFrame(dict(item_id=items.item_id.to_numpy()[hi], week_start=np.array(hist_weeks, dtype=object)[ht],
                                units=Y[hi, ht]))
    opt_df = opts[["item_id", "supplier_id", "unit_price", "moq", "lead_days", "is_preferred", "price_score",
                   "lead_time_score", "on_time_score", "quality_score", "material_score", "can_meet_need_date",
                   "weeks_late_vs_need", "total_score", "rank"]].rename(columns={
        "unit_price": "unit_price_gbp", "moq": "minimum_order_quantity", "lead_days": "lead_time_days",
        "rank": "score_rank"}).round(3)

    params_snapshot = {k: v for k, v in P.items()}
    timings["compute"] = round(time.time() - t0 - timings["load_inputs"], 1)
    t_write = time.time()
    write_outputs(conn, dict(
        sales_history_weekly=hist_df, demand_forecast=fc_df, projected_stock=proj_df, sku_plan=sku_plan,
        order_recommendation=rec_df, supplier_option_score=opt_df, supplier_scorecard=scorecard, risk_flag=flag_df))
    timings["write_outputs"] = round(time.time() - t_write, 1)
    secs = round(time.time() - t0, 1)
    cur = conn.cursor()
    cur.execute("""INSERT INTO kdapt_plan.planning_run (run_at, as_of_date, triggered_by, sku_count, seconds,
                   parameters, status_counts, flag_counts) VALUES (now(), %s, %s, %s, %s, %s, %s, %s) RETURNING run_id""",
                (as_of, triggered_by, n, secs, json.dumps(params_snapshot),
                 json.dumps(pd.Series(status).value_counts().to_dict()),
                 json.dumps(flag_df.flag_type.value_counts().to_dict() if len(flag_df) else {})))
    run_id = cur.fetchone()[0]
    conn.commit()
    return PlanResult(run_id, n, secs, timings, pd.Series(status).value_counts().to_dict(),
                      flag_df.flag_type.value_counts().to_dict() if len(flag_df) else {})


# ─────────────────────────────────────────────────────────────────────────────
# Write
# ─────────────────────────────────────────────────────────────────────────────
OUTPUT_DDL = {
    "sales_history_weekly": """item_id integer NOT NULL REFERENCES sage.stock_item(item_id), week_start date NOT NULL,
        units numeric(12,1) NOT NULL, PRIMARY KEY (item_id, week_start)""",
    "demand_forecast": """item_id integer NOT NULL REFERENCES sage.stock_item(item_id), week_start date NOT NULL,
        forecast_units numeric(12,1) NOT NULL, lower_80_units numeric(12,1) NOT NULL, upper_80_units numeric(12,1) NOT NULL,
        committed_units numeric(12,0) NOT NULL, planned_demand_units numeric(12,1) NOT NULL, PRIMARY KEY (item_id, week_start)""",
    "projected_stock": """item_id integer NOT NULL REFERENCES sage.stock_item(item_id), week_start date NOT NULL,
        opening_units numeric(12,0) NOT NULL, inbound_units numeric(12,0) NOT NULL, demand_units numeric(12,0) NOT NULL,
        closing_units numeric(12,0) NOT NULL, safety_stock_units numeric(12,0) NOT NULL, is_below_safety boolean NOT NULL,
        is_stockout boolean NOT NULL, PRIMARY KEY (item_id, week_start)""",
    "sku_plan": """item_id integer PRIMARY KEY REFERENCES sage.stock_item(item_id), item_code varchar(20) NOT NULL,
        item_name varchar(120) NOT NULL, product_group varchar(60) NOT NULL, abc_class char(1) NOT NULL,
        lifecycle_status varchar(15) NOT NULL, on_hand_units integer NOT NULL, allocated_units integer NOT NULL,
        in_transit_units integer NOT NULL, on_order_units integer NOT NULL, stock_value_gbp numeric(14,2) NOT NULL,
        open_po_value_gbp numeric(14,2) NOT NULL, avg_weekly_demand_next_13w numeric(12,1) NOT NULL,
        forecast_next_4w numeric(12,0) NOT NULL, forecast_next_13w numeric(12,0) NOT NULL,
        forecast_horizon_total numeric(12,0) NOT NULL, weeks_of_cover numeric(8,1) NOT NULL,
        weeks_of_cover_on_hand numeric(8,1) NOT NULL, safety_stock_units integer NOT NULL,
        reorder_point_units integer NOT NULL, sage_reorder_level integer NOT NULL, lead_time_weeks numeric(6,1) NOT NULL,
        first_below_safety_week date, projected_stockout_week date, weeks_until_stockout integer,
        max_shortage_units integer NOT NULL,
        next_inbound_eta date, plan_status varchar(20) NOT NULL, forecast_wape_pct numeric(8,1),
        sage_reorder_would_trigger boolean NOT NULL""",
    "order_recommendation": """item_id integer PRIMARY KEY REFERENCES sage.stock_item(item_id), recommended_qty integer NOT NULL,
        need_by_date date NOT NULL, order_by_date date NOT NULL, days_until_order_by integer NOT NULL,
        urgency varchar(25) NOT NULL,
        recommended_supplier_id integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
        preferred_supplier_id integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id),
        switch_from_preferred boolean NOT NULL, unit_price_gbp numeric(10,2) NOT NULL,
        estimated_cost_gbp numeric(14,2) NOT NULL, lead_time_days integer NOT NULL, supplier_score numeric(6,1) NOT NULL,
        alternative_supplier_id integer REFERENCES sage.pl_supplier_account(supplier_id), alternative_score numeric(6,1),
        action varchar(300) NOT NULL""",
    "supplier_option_score": """item_id integer NOT NULL REFERENCES sage.stock_item(item_id),
        supplier_id integer NOT NULL REFERENCES sage.pl_supplier_account(supplier_id), unit_price_gbp numeric(10,2) NOT NULL,
        minimum_order_quantity integer NOT NULL, lead_time_days integer NOT NULL, is_preferred boolean NOT NULL,
        price_score numeric(6,3) NOT NULL, lead_time_score numeric(6,3) NOT NULL, on_time_score numeric(6,3) NOT NULL,
        quality_score numeric(6,3) NOT NULL, material_score numeric(6,3) NOT NULL, can_meet_need_date boolean NOT NULL,
        weeks_late_vs_need integer NOT NULL, total_score numeric(6,1) NOT NULL, score_rank integer NOT NULL,
        PRIMARY KEY (item_id, supplier_id)""",
    "supplier_scorecard": """supplier_id integer PRIMARY KEY REFERENCES sage.pl_supplier_account(supplier_id),
        supplier_account_number varchar(10) NOT NULL, supplier_name varchar(80) NOT NULL, country varchar(40) NOT NULL,
        skus_supplied integer NOT NULL, skus_preferred integer NOT NULL, recent_receipts integer NOT NULL,
        on_time_pct_12m numeric(6,1) NOT NULL,
        on_time_pct_recent_26w numeric(6,1) NOT NULL, on_time_change_pts numeric(6,1) NOT NULL,
        avg_days_late_when_late numeric(6,1) NOT NULL, reject_rate_pct_12m numeric(6,2) NOT NULL,
        capacity_utilisation_pct numeric(6,1) NOT NULL, worst_material_status varchar(10) NOT NULL,
        open_po_value_gbp numeric(14,2) NOT NULL, in_transit_value_gbp numeric(14,2) NOT NULL,
        delayed_shipments integer NOT NULL, overall_score numeric(6,1) NOT NULL, risk_level varchar(10) NOT NULL""",
    "risk_flag": """flag_id integer PRIMARY KEY, flag_type varchar(40) NOT NULL, severity varchar(10) NOT NULL,
        message varchar(500) NOT NULL, item_id integer REFERENCES sage.stock_item(item_id),
        supplier_id integer REFERENCES sage.pl_supplier_account(supplier_id),
        shipment_id integer REFERENCES sage.pop_shipment(shipment_id), value_at_risk_gbp numeric(14,2),
        detected_on date NOT NULL""",
}


def ensure_run_table(cur):
    cur.execute("""CREATE TABLE IF NOT EXISTS kdapt_plan.planning_run (
        run_id serial PRIMARY KEY, run_at timestamp NOT NULL, as_of_date date NOT NULL, triggered_by varchar(40) NOT NULL,
        sku_count integer NOT NULL, seconds numeric(8,1) NOT NULL, parameters jsonb NOT NULL,
        status_counts jsonb NOT NULL, flag_counts jsonb NOT NULL)""")


def _history_unchanged(cur, hist: pd.DataFrame) -> bool:
    """True when kdapt_plan.sales_history_weekly already holds exactly this history."""
    cur.execute("SELECT to_regclass('kdapt_plan.sales_history_weekly') IS NOT NULL")
    if not cur.fetchone()[0]:
        return False
    cur.execute("SELECT count(*), coalesce(sum(units), 0), max(week_start) FROM kdapt_plan.sales_history_weekly")
    n, total, last = cur.fetchone()
    return (n == len(hist) and abs(float(total) - float(hist.units.sum())) < 0.5
            and last == (max(hist.week_start) if len(hist) else None))


def write_outputs(conn, frames: dict[str, pd.DataFrame]):
    """Rebuild the output tables: one DDL batch, then one COPY per table (the link is high-latency)."""
    cur = conn.cursor()
    ensure_run_table(cur)
    names = list(OUTPUT_DDL)
    if _history_unchanged(cur, frames["sales_history_weekly"]):
        names.remove("sales_history_weekly")  # parameter-only re-plans skip the 100k+ row rewrite
    cur.execute("; ".join(f"DROP TABLE IF EXISTS kdapt_plan.{name} CASCADE; "
                          f"CREATE TABLE kdapt_plan.{name} ({OUTPUT_DDL[name]})" for name in names))
    for name in names:
        df = frames[name]
        if len(df):
            for c in df.columns:
                if df[c].dtype == object and df[c].map(lambda v: isinstance(v, (float, np.floating)) and np.isnan(v)).any():
                    df[c] = df[c].astype(object).where(df[c].notna(), None)
                if str(df[c].dtype) == "float64" and c.endswith("_id"):
                    df[c] = df[c].astype("Int64")
            buf = io.StringIO()
            df.to_csv(buf, index=False, header=False, na_rep="\\N")
            buf.seek(0)
            cur.copy_expert(f"COPY kdapt_plan.{name} ({', '.join(df.columns)}) FROM STDIN WITH (FORMAT csv, NULL '\\N')",
                            buf)
