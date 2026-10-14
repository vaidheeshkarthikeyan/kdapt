"""
generate_sample_data.py
-----------------------
Generates synthetic monthly sales data covering Jan 2022 – Dec 2024 (36 months).
Saves the result to sample_data/sales_data.csv in the same directory as this script.

No darts dependency – uses only pandas and numpy.
"""

import os
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SEED = 42
N_MONTHS = 36                    # Jan 2022 – Dec 2024
START_DATE = "2022-01-01"
TREND_START = 130_000            # approximate revenue at month 0
TREND_END = 200_000              # approximate revenue at month 35
NOISE_FRACTION = 0.05            # 5 % Gaussian noise

# Multiplicative seasonal factors (index 0 = January)
SEASONAL_FACTORS = [
    1.05,   # Jan  – post-holiday dip starting to recover
    0.95,   # Feb  – quiet month
    1.00,   # Mar  – neutral
    1.05,   # Apr  – spring uptick
    1.10,   # May  – pre-summer ramp
    1.00,   # Jun  – neutral
    0.85,   # Jul  – summer slowdown
    0.85,   # Aug  – summer slowdown
    1.05,   # Sep  – back-to-school / fall ramp
    1.10,   # Oct  – Q4 buildup
    1.15,   # Nov  – pre-holiday surge
    1.35,   # Dec  – holiday peak
]

# Units-sold conversion: ~1 unit per $45 of revenue on average
REVENUE_PER_UNIT = 45.0


def generate(seed: int = SEED) -> pd.DataFrame:
    """Return a DataFrame with columns: date, sales_revenue, units_sold."""
    rng = np.random.default_rng(seed)

    dates = pd.date_range(start=START_DATE, periods=N_MONTHS, freq="MS")

    # Linear trend (month index 0 … 35)
    t = np.arange(N_MONTHS, dtype=float)
    trend = TREND_START + (TREND_END - TREND_START) * (t / (N_MONTHS - 1))

    # Multiplicative seasonality
    month_indices = dates.month - 1          # 0-based
    seasonality = np.array([SEASONAL_FACTORS[m] for m in month_indices])

    # Gaussian noise (multiplicative)
    noise = rng.normal(loc=1.0, scale=NOISE_FRACTION, size=N_MONTHS)

    revenue = (trend * seasonality * noise).round(2)

    # Units sold derived from revenue with a small independent noise component
    unit_noise = rng.normal(loc=1.0, scale=0.03, size=N_MONTHS)
    units = np.maximum(1, (revenue / REVENUE_PER_UNIT * unit_noise).round(0).astype(int))

    df = pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "sales_revenue": revenue,
        "units_sold": units,
    })
    return df


def main() -> None:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(script_dir, "sales_data.csv")

    df = generate()
    df.to_csv(output_path, index=False)

    print(f"[generate_sample_data] Saved {len(df)} rows to: {output_path}")
    print(f"  date range : {df['date'].iloc[0]} – {df['date'].iloc[-1]}")
    print(f"  revenue    : min={df['sales_revenue'].min():,.0f}  "
          f"max={df['sales_revenue'].max():,.0f}  "
          f"mean={df['sales_revenue'].mean():,.0f}")
    print(f"  units_sold : min={df['units_sold'].min()}  "
          f"max={df['units_sold'].max()}  "
          f"mean={df['units_sold'].mean():.0f}")


if __name__ == "__main__":
    main()
