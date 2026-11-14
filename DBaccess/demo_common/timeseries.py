"""Time-series helpers shared by the demo generators."""

from __future__ import annotations

import datetime as dt

import numpy as np


def monday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def _raw_season_curve(profile: str, x: np.ndarray) -> np.ndarray:
    two_pi = 2 * np.pi
    if profile == "general":
        return 1 + 0.12 * np.cos(two_pi * (x - 48) / 52)
    if profile == "general_q4":
        return 1 + 0.55 * np.exp(-((x - 47) / 4.0) ** 2)
    if profile == "winter_mild":
        return 1 + 0.30 * np.cos(two_pi * (x - 2) / 52)
    if profile == "heating":
        return np.clip(1 + 0.95 * np.cos(two_pi * (x - 50) / 52), 0.12, None)
    if profile == "storage":
        return 1 + 0.45 * np.exp(-((x - 3) / 2.5) ** 2) + 0.30 * np.exp(-((x - 36) / 3.0) ** 2)
    if profile == "garden":
        return 0.25 + 1.9 * np.exp(-((x - 23) / 7.0) ** 2)
    if profile == "christmas":
        # B2B: retailers buy Christmas stock Sep-early Dec, peaking early Nov.
        return 0.04 + 7.0 * np.exp(-((x - 45) / 4.2) ** 2)
    # Retail apparel seasons (consumer purchase timing, week of year)
    if profile == "apparel_spring":
        return 0.35 + 1.6 * np.exp(-((x - 14) / 6.0) ** 2)
    if profile == "apparel_summer":
        return 0.30 + 1.7 * np.exp(-((x - 26) / 6.5) ** 2)
    if profile == "apparel_fall":
        return 0.35 + 1.5 * np.exp(-((x - 40) / 6.0) ** 2)
    if profile == "apparel_holiday":
        return 0.45 + 2.2 * np.exp(-((x - 49) / 3.5) ** 2)
    if profile == "apparel_core":
        return 1 + 0.25 * np.exp(-((x - 33) / 2.5) ** 2) + 0.45 * np.exp(-((x - 48) / 3.0) ** 2)
    return np.ones_like(x)


def season_curve(profile: str, woy: np.ndarray) -> np.ndarray:
    """Week-of-year multiplier, normalised to mean 1 over a 52-week year."""
    year = _raw_season_curve(profile, np.arange(1, 53, dtype=float))
    return _raw_season_curve(profile, np.asarray(woy).astype(float)) / year.mean()


def nb_sample(rng: np.random.Generator, mu: np.ndarray, k: float = 6.0) -> np.ndarray:
    """Negative-binomial (gamma-Poisson) counts with mean mu."""
    mu = np.maximum(mu, 0)
    lam = rng.gamma(shape=k, scale=np.where(mu > 0, mu / k, 0))
    return rng.poisson(lam)


def round_up(q: float, multiple: int) -> int:
    multiple = max(1, int(multiple))
    return int(np.ceil(max(q, 0) / multiple) * multiple)


# ── US calendar ──────────────────────────────────────────────────────────────
def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> dt.date:
    d = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def us_holidays(year: int) -> dict[dt.date, str]:
    """Federal holidays plus the big retail days, for one calendar year."""
    thanksgiving = _nth_weekday(year, 11, 3, 4)
    return {
        dt.date(year, 1, 1): "New Year's Day",
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Presidents' Day",
        _last_weekday(year, 5, 0): "Memorial Day",
        dt.date(year, 7, 4): "Independence Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        thanksgiving: "Thanksgiving",
        thanksgiving + dt.timedelta(days=1): "Black Friday",
        thanksgiving + dt.timedelta(days=4): "Cyber Monday",
        dt.date(year, 12, 24): "Christmas Eve",
        dt.date(year, 12, 25): "Christmas Day",
        dt.date(year, 12, 31): "New Year's Eve",
    }


def retail_day_factor(d: dt.date) -> float:
    """Daily consumer-traffic multiplier: weekday shape plus US retail events."""
    weekday_shape = (0.82, 0.80, 0.85, 0.92, 1.12, 1.45, 1.04)[d.weekday()]
    hol = us_holidays(d.year).get(d)
    event = {
        "Black Friday": 3.2, "Cyber Monday": 1.6, "Thanksgiving": 0.45,
        "Christmas Day": 0.0, "Christmas Eve": 1.3, "New Year's Day": 0.5,
        "Memorial Day": 1.35, "Labor Day": 1.3, "Independence Day": 0.9,
    }.get(hol, 1.0)
    # December ramp to Christmas, back-to-school (late Jul-Aug)
    if d.month == 12 and d.day < 24:
        event *= 1.0 + 0.9 * d.day / 23
    if (d.month == 7 and d.day >= 20) or (d.month == 8 and d.day <= 25):
        event *= 1.12
    return weekday_shape * event
