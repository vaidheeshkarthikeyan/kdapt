"""Check an AI answer against a hand-written reference query.

A graded question carries a reference SQL (plain Postgres on the demo
schemas) and a spec saying which reference columns identify a row ("keys")
and whether row order matters ("ordered", for rankings). The AI's result
set passes when every reference row can be found in it and every number
in that row matches a number in the AI row.

Tolerances, so that a correct answer is not failed on presentation:
- rounding: |a - b| <= max(0.051, 0.5% of b), and whole-dollar rounding
  (|a - b| <= 0.5) for values of 100 or more;
- percent vs fraction: 0.153 and 15.3 match;
- months: a reference date 2026-10-01 matches '2026-10-01 00:00:00', '2026-10'
  and 'October 2026'; a week start date only matches the same date.
- numbers formatted as text ("2.37%", "$1,234.56", "0.81 pp") count as numbers;
- the AI may add columns, and (unless the question is a ranking) rows.
"""

from __future__ import annotations

import datetime as dt
import decimal
import re

from demo_common.db import connect

_MONTHS = ["january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december"]
# Numbers the AI formatted as text: "2.37%", "$1,234.56", "0.81 pp", "-12".
_NUM_TEXT_RE = re.compile(r"^\(?[$€£]?\s*([+-]?\d[\d,]*(?:\.\d+)?|[+-]?\.\d+)\s*(?:%|pp|pts?|points?|usd)?\)?$", re.I)
_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[ T]00:00:00(?:\.0+)?\s?(?:[+-]00(?::?00)?|Z)?)?$")


def run_reference(sql: str) -> tuple[list[str], list[list]]:
    with connect() as conn:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            return cols, [list(r) for r in cur.fetchall()]


def _norm(v):
    """number -> float, date -> 'YYYY-MM-DD', other -> lower-case text, None -> None."""
    if v is None:
        return None
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, (int, float, decimal.Decimal)):
        return float(v)
    if isinstance(v, dt.datetime):
        return v.date().isoformat() if v.time() == dt.time(0) else v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    s = str(v).strip()
    m = _DATE_RE.match(s)
    if m:
        return m.group(1)
    m = _NUM_TEXT_RE.match(s)
    if m:
        return float(m.group(1).replace(",", ""))
    if s in ("%", "$", "-", ""):
        return None
    return s.lower()


def _is_num(v) -> bool:
    return isinstance(v, float)


def _num_close(ref: float, ai: float) -> bool:
    def close(a, b):
        tol = max(0.051, 0.005 * abs(b))
        if abs(b) >= 100:
            tol = max(tol, 0.5)
        return abs(a - b) <= tol
    return close(ai, ref) or close(ai * 100, ref) or close(ai, ref * 100)


def _key_match(ref, ai_values: list) -> bool:
    if ref is None:
        return any(v is None for v in ai_values)
    if _is_num(ref):
        return any(_is_num(v) and abs(v - ref) < 1e-6 for v in ai_values)
    for v in ai_values:
        if v is None or _is_num(v):
            continue
        if v == ref:
            return True
        # month keys: reference first-of-month date vs '2026-10' / 'october 2026'
        if re.match(r"^\d{4}-\d{2}-01$", ref):
            y, mth = ref[:4], int(ref[5:7])
            if v == ref[:7] or v.startswith(ref[:7] + "-01") or (y in v and _MONTHS[mth - 1] in v):
                return True
    return False


def compare(ref_cols: list[str], ref_rows: list[list], ai_cols: list[str], ai_rows: list[list],
            keys: list[tuple[str, ...]] | None = None, ordered: bool = False) -> tuple[bool, str]:
    """Return (passed, reason). `keys`: groups of alternative reference column names;
    a row matches when, for every group, one of its columns' values appears in the AI row."""
    if not ref_rows:
        return False, "reference query returned no rows (fix the question or the data)"
    if not ai_rows:
        return False, "AI result has no rows"
    keys = keys or []
    idx = {c: i for i, c in enumerate(ref_cols)}
    for group in keys:
        for c in group:
            if c not in idx:
                raise ValueError(f"key column {c!r} not in reference columns {ref_cols}")
    key_idx = {idx[c] for g in keys for c in g}
    ai_norm = [[_norm(v) for v in r] for r in ai_rows]
    last = -1
    for rrow in ref_rows:
        rn = [_norm(v) for v in rrow]
        label = " / ".join(str(rn[idx[g[0]]]) for g in keys) or "(single row)"
        candidates = [i for i, arow in enumerate(ai_norm)
                      if all(any(_key_match(rn[idx[c]], arow) for c in g) for g in keys)]
        if not keys:
            candidates = list(range(len(ai_norm)))
        if not candidates:
            return False, f"row {label!r} missing from the AI result"
        nums = [(ref_cols[i], v) for i, v in enumerate(rn) if i not in key_idx and _is_num(v)]
        hit = None
        for i in candidates:
            ai_nums = [v for v in ai_norm[i] if _is_num(v)]
            if all(any(_num_close(v, a) for a in ai_nums) for _, v in nums):
                hit = i
                break
        if hit is None:
            i = candidates[0]
            bad = [f"{c}={v:g}" for c, v in nums
                   if not any(_num_close(v, a) for a in ai_norm[i] if _is_num(a))]
            return False, f"row {label!r}: expected {', '.join(bad)}; AI row {ai_rows[i]}"
        if ordered:
            if hit <= last:
                return False, f"row {label!r} is out of order in the AI result"
            last = hit
    return True, f"{len(ref_rows)} reference rows matched"
