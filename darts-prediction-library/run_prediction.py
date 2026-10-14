#!/usr/bin/env python
"""
run_prediction.py
-----------------
Entry-point script for the darts-prediction-library.

Usage
-----
    python run_prediction.py                          # defaults
    python run_prediction.py --periods 6 --no-browser
    python run_prediction.py --models exponential_smoothing,prophet --matplotlib
    python run_prediction.py --csv path/to/data.csv --output results/
"""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import os
import sys
import time
import webbrowser
from pathlib import Path

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("run_prediction")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).parent.resolve()
DEFAULT_CSV = SCRIPT_DIR / "sample_data" / "sales_data.csv"
DEFAULT_OUTPUT = SCRIPT_DIR / "output"


# ---------------------------------------------------------------------------
# Inline sample-data generation (mirrors generate_sample_data.py logic)
# ---------------------------------------------------------------------------

def _generate_sample_data(output_csv: Path) -> None:
    """
    Generate synthetic monthly sales data and write to *output_csv*.
    Mirrors the logic in sample_data/generate_sample_data.py so that
    run_prediction.py is fully self-contained even if the sample_data
    package is not on sys.path.
    """
    try:
        # Prefer the canonical module when available
        spec_path = SCRIPT_DIR / "sample_data" / "generate_sample_data.py"
        if spec_path.exists():
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "generate_sample_data", str(spec_path)
            )
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            df = mod.generate()
            output_csv.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(str(output_csv), index=False)
            logger.info("Generated sample data via module: %s", output_csv)
            return
    except Exception as exc:
        logger.debug("Module import fallback triggered: %s", exc)

    # Fallback: inline generation
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(42)
    n = 36
    dates = pd.date_range("2022-01-01", periods=n, freq="MS")
    trend = 130_000 + (200_000 - 130_000) * (np.arange(n) / (n - 1))
    seasonal = np.array([
        1.05, 0.95, 1.00, 1.05, 1.10, 1.00,
        0.85, 0.85, 1.05, 1.10, 1.15, 1.35,
    ] * 3)
    noise = rng.normal(1.0, 0.05, n)
    revenue = (trend * seasonal * noise).round(2)
    units = np.maximum(1, (revenue / 45 * rng.normal(1.0, 0.03, n)).round(0).astype(int))
    df = pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "sales_revenue": revenue,
        "units_sold": units,
    })
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(str(output_csv), index=False)
    logger.info("Generated sample data (inline): %s", output_csv)


# ---------------------------------------------------------------------------
# Console summary table
# ---------------------------------------------------------------------------

def _print_summary(results: dict) -> None:
    col_widths = [28, 10, 12, 12, 10, 14]
    headers = ["Model", "Status", "MAE", "RMSE", "MAPE", "Time (ms)"]
    sep = "+" + "+".join("-" * w for w in col_widths) + "+"
    header_row = "|" + "|".join(
        f" {h:<{col_widths[i]-1}}" for i, h in enumerate(headers)
    ) + "|"

    print()
    print("=" * 90)
    print("  FORECAST RESULTS SUMMARY")
    print("=" * 90)
    print(sep)
    print(header_row)
    print(sep)

    for name, result in results.items():
        m = result.metrics
        mae_str  = f"${m['MAE']:>9,.0f}" if m.get("MAE")  is not None else "     N/A"
        rmse_str = f"${m['RMSE']:>9,.0f}" if m.get("RMSE") is not None else "     N/A"
        mape_str = f"{m['MAPE']:>7.2f}%" if m.get("MAPE") is not None else "   N/A"
        time_str = f"{result.execution_time_ms:>10.0f}"

        row = "|" + "|".join([
            f" {name:<{col_widths[0]-1}}",
            f" {result.status:<{col_widths[1]-1}}",
            f" {mae_str:<{col_widths[2]-1}}",
            f" {rmse_str:<{col_widths[3]-1}}",
            f" {mape_str:<{col_widths[4]-1}}",
            f" {time_str:<{col_widths[5]-1}}",
        ]) + "|"
        print(row)

    print(sep)
    print()

    # Best-model by MAPE
    successful = {
        n: r for n, r in results.items()
        if r.status == "success" and r.metrics.get("MAPE") is not None
    }
    if successful:
        best = min(successful, key=lambda n: successful[n].metrics["MAPE"])
        print(f"  Best model by MAPE: {best.upper()}  "
              f"({successful[best].metrics['MAPE']:.2f}%)")
        print()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run darts-based probabilistic sales forecasting.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples
--------
  python run_prediction.py
  python run_prediction.py --periods 6 --no-browser
  python run_prediction.py --models exponential_smoothing,prophet --matplotlib
  python run_prediction.py --csv data/my_sales.csv --output results/
        """,
    )
    parser.add_argument(
        "--csv",
        default=str(DEFAULT_CSV),
        help="Path to input CSV file (default: sample_data/sales_data.csv).",
    )
    parser.add_argument(
        "--periods",
        type=int,
        default=12,
        help="Number of future periods to forecast (default: 12).",
    )
    parser.add_argument(
        "--models",
        default="exponential_smoothing,arima,prophet",
        help=(
            "Comma-separated list of models to use "
            "(default: exponential_smoothing,arima,prophet). "
            "Available: exponential_smoothing, arima, prophet, linear_regression."
        ),
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Directory for output files (default: output/).",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the HTML fan chart in a browser.",
    )
    parser.add_argument(
        "--matplotlib",
        action="store_true",
        help="Also produce a Matplotlib PNG fan chart.",
    )
    parser.add_argument(
        "--date-col",
        default="date",
        help="Name of the date column in the CSV (default: date).",
    )
    parser.add_argument(
        "--target-col",
        default="sales_revenue",
        help="Name of the target column in the CSV (default: sales_revenue).",
    )
    parser.add_argument(
        "--train-split",
        type=float,
        default=0.85,
        help="Fraction of data used for training (default: 0.85).",
    )
    parser.add_argument(
        "--num-samples",
        type=int,
        default=200,
        help="Monte-Carlo samples for probabilistic models (default: 200).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG-level logging.",
    )
    return parser.parse_args(argv)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    args = parse_args(argv)

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # ------------------------------------------------------------------
    # Resolve paths
    # ------------------------------------------------------------------
    csv_path   = Path(args.csv).resolve()
    output_dir = Path(args.output).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    html_path    = output_dir / "fan_chart.html"
    png_path     = output_dir / "fan_chart.png"
    json_path    = output_dir / "results.json"

    # ------------------------------------------------------------------
    # Ensure CSV exists – generate sample data if not
    # ------------------------------------------------------------------
    if not csv_path.exists():
        logger.info("CSV not found at %s – generating sample data …", csv_path)
        _generate_sample_data(csv_path)

    if not csv_path.exists():
        logger.error("Could not generate or find CSV: %s", csv_path)
        return 1

    # ------------------------------------------------------------------
    # Import predictor package (must be in sys.path)
    # ------------------------------------------------------------------
    sys.path.insert(0, str(SCRIPT_DIR))
    try:
        from predictor import DartsPredictor
        from predictor import create_fan_chart_plotly, create_fan_chart_matplotlib
    except ImportError as exc:
        logger.error(
            "Failed to import predictor package. "
            "Make sure you have installed requirements.txt. Error: %s",
            exc,
        )
        return 1

    # ------------------------------------------------------------------
    # Parse model list
    # ------------------------------------------------------------------
    model_list = [m.strip() for m in args.models.split(",") if m.strip()]
    logger.info("Models requested: %s", model_list)

    # ------------------------------------------------------------------
    # Build and run predictor
    # ------------------------------------------------------------------
    t_total = time.perf_counter()

    logger.info("Loading data from: %s", csv_path)
    predictor = DartsPredictor.from_csv(
        str(csv_path),
        date_col=args.date_col,
        target_col=args.target_col,
        models=model_list,
        forecast_horizon=args.periods,
        num_samples=args.num_samples,
    )

    logger.info("Fitting models …")
    predictor.fit(train_split=args.train_split)

    logger.info("Generating forecasts with back-test …")
    results = predictor.predict_with_backtest()

    elapsed_total = (time.perf_counter() - t_total) * 1000
    logger.info("Total pipeline time: %.0f ms", elapsed_total)

    # ------------------------------------------------------------------
    # Console summary
    # ------------------------------------------------------------------
    _print_summary(results)

    # ------------------------------------------------------------------
    # Build chart title
    # ------------------------------------------------------------------
    successful_names = [n for n, r in results.items() if r.status == "success"]
    chart_title = (
        f"Sales Revenue Forecast — "
        f"{args.periods}-Period Outlook  |  "
        f"Models: {', '.join(successful_names)}"
    )

    # ------------------------------------------------------------------
    # Plotly fan chart (always produced)
    # ------------------------------------------------------------------
    logger.info("Rendering Plotly fan chart …")
    try:
        fig_plotly = create_fan_chart_plotly(
            historical_series=predictor._series,
            predictions=results,
            title=chart_title,
            output_path=str(html_path),
            show=False,
        )
        logger.info("Saved HTML fan chart: %s", html_path)
    except Exception as exc:
        logger.error("Plotly chart failed: %s", exc, exc_info=True)

    # ------------------------------------------------------------------
    # PNG via kaleido, with fallback to matplotlib
    # ------------------------------------------------------------------
    png_saved = False

    if not args.matplotlib:
        # Try kaleido first
        try:
            import kaleido  # noqa: F401 – just checking availability
            fig_plotly.write_image(str(png_path), width=1400, height=700, scale=2)
            logger.info("Saved PNG via kaleido: %s", png_path)
            png_saved = True
        except Exception as exc:
            logger.warning(
                "kaleido PNG export failed (%s) – falling back to matplotlib.", exc
            )

    if args.matplotlib or not png_saved:
        logger.info("Rendering Matplotlib fan chart …")
        try:
            create_fan_chart_matplotlib(
                historical_series=predictor._series,
                predictions=results,
                title=chart_title,
                output_path=str(png_path),
                show=False,
            )
            logger.info("Saved PNG fan chart: %s", png_path)
        except Exception as exc:
            logger.error("Matplotlib chart failed: %s", exc, exc_info=True)

    # ------------------------------------------------------------------
    # Save JSON results
    # ------------------------------------------------------------------
    try:
        full_output = predictor.to_dict(results)
        full_output["run_metadata"] = {
            "csv_path": str(csv_path),
            "output_dir": str(output_dir),
            "periods": args.periods,
            "models": model_list,
            "train_split": args.train_split,
            "total_pipeline_ms": round(elapsed_total, 1),
        }
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(full_output, fh, indent=2, default=str)
        logger.info("Saved JSON results: %s", json_path)
    except Exception as exc:
        logger.error("Failed to save JSON: %s", exc, exc_info=True)

    # ------------------------------------------------------------------
    # Print file locations
    # ------------------------------------------------------------------
    print("Output files")
    print("-" * 50)
    for label, path in [
        ("HTML fan chart", html_path),
        ("PNG fan chart ", png_path),
        ("JSON results  ", json_path),
    ]:
        status = "OK" if path.exists() else "MISSING"
        print(f"  [{status}]  {label}: {path}")
    print()

    # ------------------------------------------------------------------
    # Open browser
    # ------------------------------------------------------------------
    if not args.no_browser and html_path.exists():
        try:
            webbrowser.open(html_path.as_uri())
            logger.info("Opened fan chart in browser.")
        except Exception as exc:
            logger.warning("Could not open browser: %s", exc)

    return 0


if __name__ == "__main__":
    sys.exit(main())
