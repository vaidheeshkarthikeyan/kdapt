# darts-prediction-library

A production-ready probabilistic time-series forecasting library built on
[Darts](https://unit8co.github.io/darts/), designed to generate visually
compelling **fan charts** that communicate forecast uncertainty across multiple
competing models.

---

## Overview

The library trains several models in parallel on your historical data, generates
probabilistic forecasts with 50 / 80 / 95 % confidence bands, back-tests each
model on a held-out validation window, and writes:

| Output | Description |
|--------|-------------|
| `output/fan_chart.html` | Interactive Plotly fan chart — model selector buttons, hover tooltips, CI bands |
| `output/fan_chart.png`  | Static PNG (via kaleido or Matplotlib fallback) |
| `output/results.json`   | Full JSON payload: historical data, forecast values, CI bands, metrics |

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run with defaults (generates sample data automatically)
python run_prediction.py

# 3. The browser opens automatically — fan_chart.html is also saved to output/
```

That's it. The script generates synthetic sales data if no CSV is present,
fits three models, and opens an interactive fan chart.

---

## Usage Examples

### Default run (3 models, 12-period forecast)
```bash
python run_prediction.py
```

### Specify a custom CSV
```bash
python run_prediction.py --csv data/my_sales.csv --date-col month --target-col revenue
```

### Choose models and forecast horizon
```bash
python run_prediction.py \
  --models exponential_smoothing,prophet,linear_regression \
  --periods 18
```

### Suppress browser, produce Matplotlib PNG instead of kaleido
```bash
python run_prediction.py --no-browser --matplotlib
```

### Full example with all flags
```bash
python run_prediction.py \
  --csv data/sales.csv \
  --date-col date \
  --target-col sales_revenue \
  --periods 12 \
  --models exponential_smoothing,arima,prophet \
  --output results/Q1_forecast \
  --train-split 0.80 \
  --num-samples 300 \
  --verbose
```

---

## Integration Guide

### Import into an existing KDAPT prediction service

```python
from predictor import DartsPredictor, create_fan_chart_plotly

# 1. Build predictor
predictor = DartsPredictor.from_csv(
    "data/sales.csv",
    date_col="date",
    target_col="sales_revenue",
    models=["exponential_smoothing", "prophet"],
    forecast_horizon=12,
)

# 2. Fit + forecast
predictor.fit(train_split=0.85)
results = predictor.predict_with_backtest()

# 3. Render chart
fig = create_fan_chart_plotly(
    historical_series=predictor._series,
    predictions=results,
    title="Q2 Revenue Forecast",
    output_path="output/forecast.html",
)

# 4. Get JSON payload for downstream consumers
import json
payload = predictor.to_dict(results)
json.dump(payload, open("output/results.json", "w"), indent=2)
```

### Use PredictionResult directly

```python
for model_name, result in results.items():
    if result.status != "success":
        print(f"{model_name}: FAILED — {result.error_message}")
        continue

    print(f"{model_name}:")
    print(f"  MAPE = {result.metrics['MAPE']:.2f}%")
    print(f"  Next period forecast: {result.forecast_values[0]:,.0f}")
    print(f"  95% CI: [{result.confidence_intervals['0.95']['lower'][0]:,.0f} – "
          f"{result.confidence_intervals['0.95']['upper'][0]:,.0f}]")
```

### Load from a pandas DataFrame

```python
import pandas as pd
from predictor import DartsPredictor

df = pd.read_csv("data/sales.csv")
predictor = DartsPredictor(models=["arima"], forecast_horizon=6)
predictor.load_data(df, date_col="date", target_col="sales_revenue")
predictor.fit()
results = predictor.predict()
```

---

## Model Descriptions

| Key | Class | Notes |
|-----|-------|-------|
| `exponential_smoothing` | `darts.models.ExponentialSmoothing` | Holt-Winters additive trend + 12-period seasonality. Fast and interpretable. Good baseline for monthly data with clear seasonal patterns. |
| `arima` | `darts.models.AutoARIMA` | Automatic ARIMA order selection via `pmdarima`. Handles non-stationary series with differencing. |
| `prophet` | `darts.models.Prophet` | Facebook/Meta Prophet. Robust to missing data and outliers. Models piecewise linear/logistic trends and multiple seasonalities. |
| `linear_regression` | `darts.models.LinearRegressionModel` | Lag-feature regression with quantile likelihood (`lags=6`). Returns native quantile intervals — no sampling required. |

### Probabilistic output

All models produce **full predictive distributions** via one of two mechanisms:

- **Sample-based** (`exponential_smoothing`, `arima`, `prophet`): `predict(n, num_samples=200)` draws 200 trajectories; quantiles are extracted from the empirical sample distribution.
- **Native quantile** (`linear_regression`): The model is fitted with `likelihood="quantile"`, returning explicit quantile forecasts at 2.5 / 10 / 25 / 50 / 75 / 90 / 97.5 %.

The 50 / 80 / 95 % confidence bands in the fan chart are symmetric around the median.

---

## Output Description

### Fan chart (HTML / PNG)

The fan chart is the primary visual deliverable. It shows:

- **Dark grey line** — observed historical series
- **Dotted line** (per model) — in-sample back-test predictions on the held-out validation window
- **Bold coloured line** — median forecast for each future period
- **Shaded bands** — 50 %, 80 %, and 95 % confidence intervals (darkest to lightest)
- **Vertical dashed line** — boundary between history and forecast
- **Model selector buttons** (HTML only) — click to isolate a single model or view all simultaneously

### results.json schema

```json
{
  "metadata": { "forecast_horizon": 12, "frequency": "MS", ... },
  "historical": { "dates": [...], "values": [...] },
  "predictions": {
    "exponential_smoothing": {
      "model_name": "exponential_smoothing",
      "status": "success",
      "execution_time_ms": 234.0,
      "forecast_dates": ["2025-01-01", ...],
      "forecast_values": [185000.0, ...],
      "confidence_intervals": {
        "0.95": { "lower": [...], "upper": [...] },
        "0.80": { "lower": [...], "upper": [...] },
        "0.50": { "lower": [...], "upper": [...] }
      },
      "backtest_dates": [...],
      "backtest_values": [...],
      "metrics": { "MAE": 4200.0, "RMSE": 5800.0, "MAPE": 2.87 }
    }
  }
}
```

---

## File Structure

```
darts-prediction-library/
├── requirements.txt                  # Python dependencies
├── run_prediction.py                 # CLI entry point
├── sample_data/
│   ├── generate_sample_data.py       # Generates synthetic sales_data.csv
│   └── sales_data.csv                # Auto-generated on first run
├── predictor/
│   ├── __init__.py                   # Package exports
│   ├── darts_predictor.py            # DartsPredictor + PredictionResult
│   └── fan_chart.py                  # Plotly + Matplotlib fan charts
└── output/                           # Created automatically
    ├── fan_chart.html
    ├── fan_chart.png
    └── results.json
```

---

## Requirements

- Python 3.10+
- See `requirements.txt` for full dependency list.
- **No PyTorch required** — uses the `u8darts[notorch]` build.

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'darts'`**
Install with `pip install -r requirements.txt`.

**Prophet install fails on Windows**
Try `conda install -c conda-forge prophet` or install `pystan` first.

**kaleido PNG export fails**
The script automatically falls back to Matplotlib. Use `--matplotlib` to force this path.

**`AutoARIMA` is very slow**
Reduce data or use `--models exponential_smoothing,prophet` to skip ARIMA.
