"""
darts_predictor.py
------------------
Core forecasting engine built on the `darts` time-series library.

Classes
-------
PredictionResult  – immutable dataclass that holds all outputs for one model
DartsPredictor    – orchestrates loading, fitting, forecasting, and back-testing
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# PredictionResult
# ---------------------------------------------------------------------------
@dataclass
class PredictionResult:
    """All outputs produced by one forecasting model."""

    model_name: str
    forecast_dates: List[str] = field(default_factory=list)
    forecast_values: List[float] = field(default_factory=list)

    # confidence_intervals["0.95"]["lower"] / ["upper"]
    confidence_intervals: Dict[str, Dict[str, List[float]]] = field(
        default_factory=lambda: {
            "0.50": {"lower": [], "upper": []},
            "0.80": {"lower": [], "upper": []},
            "0.95": {"lower": [], "upper": []},
        }
    )

    backtest_dates: List[str] = field(default_factory=list)
    backtest_values: List[float] = field(default_factory=list)

    metrics: Dict[str, Optional[float]] = field(
        default_factory=lambda: {"MAE": None, "RMSE": None, "MAPE": None}
    )

    execution_time_ms: float = 0.0
    status: str = "pending"          # "success" | "failed" | "pending"
    error_message: Optional[str] = None

    # ------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "model_name": self.model_name,
            "status": self.status,
            "error_message": self.error_message,
            "execution_time_ms": round(self.execution_time_ms, 1),
            "forecast_dates": self.forecast_dates,
            "forecast_values": [round(v, 4) for v in self.forecast_values],
            "confidence_intervals": {
                level: {
                    "lower": [round(v, 4) for v in bounds["lower"]],
                    "upper": [round(v, 4) for v in bounds["upper"]],
                }
                for level, bounds in self.confidence_intervals.items()
            },
            "backtest_dates": self.backtest_dates,
            "backtest_values": [round(v, 4) for v in self.backtest_values],
            "metrics": {
                k: (round(v, 4) if v is not None else None)
                for k, v in self.metrics.items()
            },
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_tolist(arr) -> List[float]:
    """Flatten a numpy array or darts values array to a plain Python list."""
    if hasattr(arr, "values"):
        arr = arr.values()
    return [float(x) for x in np.array(arr).flatten()]


def _dates_to_str(time_index) -> List[str]:
    """Convert a pandas DatetimeIndex / PeriodIndex to ISO-8601 strings."""
    return [str(d)[:10] for d in time_index]


# ---------------------------------------------------------------------------
# Model registry
# ---------------------------------------------------------------------------

def _get_seasonal_periods(frequency: str) -> int:
    """Return the most appropriate seasonal periods for ExponentialSmoothing."""
    # Drop an anchor suffix first (W-MON→W, QS-JAN→QS), then MS→M, QS→Q, AS→A
    f = frequency.upper().split("-")[0].rstrip("S") or "S"
    mapping = {
        "D":  7,   # weekly seasonality within daily data
        "W":  52,  # annual seasonality within weekly data
        "M":  12,  # monthly
        "Q":  4,   # quarterly
        "A":  1,   # annual (no intra-year cycle)
        "Y":  1,
        "H":  24,  # hourly
    }
    return mapping.get(f, 12)


def _build_model_registry(frequency: str = "MS"):
    """
    Build and return the model registry dict.
    Deferred import so that import-time errors don't break the whole module
    if a particular optional dependency is missing.
    """
    registry: Dict[str, Any] = {}
    seasonal_periods = _get_seasonal_periods(frequency)

    # --- ExponentialSmoothing -------------------------------------------
    try:
        from darts.models import ExponentialSmoothing
        from darts.utils.utils import ModelMode, SeasonalityMode
        registry["exponential_smoothing"] = lambda: ExponentialSmoothing(
            trend=ModelMode.ADDITIVE,
            seasonal=SeasonalityMode.ADDITIVE,
            seasonal_periods=seasonal_periods,
        )
    except Exception as exc:
        logger.warning("ExponentialSmoothing unavailable: %s", exc)

    # --- AutoARIMA ----------------------------------------------------------
    try:
        from darts.models import AutoARIMA
        registry["arima"] = lambda: AutoARIMA()
    except Exception as exc:
        logger.warning("AutoARIMA unavailable: %s", exc)

    # --- Prophet ------------------------------------------------------------
    try:
        from darts.models import Prophet
        registry["prophet"] = lambda: Prophet()
    except Exception as exc:
        logger.warning("Prophet unavailable: %s", exc)

    # --- LinearRegressionModel ----------------------------------------------
    try:
        from darts.models import LinearRegressionModel
        registry["linear_regression"] = lambda: LinearRegressionModel(
            lags=6,
            likelihood="quantile",
            quantiles=[0.025, 0.10, 0.25, 0.50, 0.75, 0.90, 0.975],
        )
    except Exception as exc:
        logger.warning("LinearRegressionModel unavailable: %s", exc)

    return registry


# ---------------------------------------------------------------------------
# DartsPredictor
# ---------------------------------------------------------------------------

class DartsPredictor:
    """
    Probabilistic time-series forecaster built on the `darts` library.

    Parameters
    ----------
    models : list[str]
        Model keys to use, e.g. ["exponential_smoothing", "arima", "prophet"].
    forecast_horizon : int
        Number of future periods to forecast.
    frequency : str
        Pandas / darts frequency alias, e.g. "MS" for month-start.
    num_samples : int
        Monte-Carlo samples for probabilistic models.
    confidence_levels : list[float]
        Symmetric confidence bands, e.g. [0.50, 0.80, 0.95].
    random_state : int
        Seed for reproducibility where supported.
    """

    SUPPORTED_MODELS = [
        "exponential_smoothing",
        "arima",
        "prophet",
        "linear_regression",
    ]

    def __init__(
        self,
        models: Optional[List[str]] = None,
        forecast_horizon: int = 12,
        frequency: str = "MS",
        num_samples: int = 200,
        confidence_levels: Optional[List[float]] = None,
        random_state: int = 42,
    ):
        self.models = models or ["exponential_smoothing", "arima", "prophet"]
        self.forecast_horizon = forecast_horizon
        self.frequency = frequency
        self.num_samples = num_samples
        self.confidence_levels = confidence_levels or [0.50, 0.80, 0.95]
        self.random_state = random_state

        self._registry = _build_model_registry(self.frequency)
        self._fitted_models: Dict[str, Any] = {}
        self._series = None          # full darts TimeSeries
        self._train_series = None
        self._val_series = None

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def load_data(
        self,
        df: pd.DataFrame,
        date_col: str = "date",
        target_col: str = "sales_revenue",
    ) -> "DartsPredictor":
        """
        Convert a pandas DataFrame to a darts TimeSeries stored internally.

        Parameters
        ----------
        df : pd.DataFrame
            Must contain at least `date_col` and `target_col` columns.
        date_col : str
            Name of the datetime column.
        target_col : str
            Name of the numeric target column.

        Returns
        -------
        self  (fluent API)
        """
        from darts import TimeSeries

        work = df[[date_col, target_col]].copy()
        work[date_col] = pd.to_datetime(work[date_col])
        work = work.sort_values(date_col).reset_index(drop=True)
        work[target_col] = pd.to_numeric(work[target_col], errors="raise")

        # Plain "W" means weeks ending on Sunday (W-SUN), but SQL week buckets
        # (DATE_TRUNC('week') = Monday) and most ERPs anchor on another day, and
        # darts then fails with "Could not correctly fill missing dates". Anchor
        # the weekly frequency on the weekday the data actually uses.
        freq = self.frequency
        if freq.upper() == "W" and len(work):
            weekday = int(work[date_col].dt.dayofweek.mode().iloc[0])
            freq = "W-" + ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"][weekday]
            if freq != "W-SUN":
                logger.info("Weekly data is anchored on %s; using freq=%s", freq[2:], freq)

        self._series = TimeSeries.from_dataframe(
            work,
            time_col=date_col,
            value_cols=[target_col],
            freq=freq,
        )
        self._target_col = target_col
        logger.info(
            "Loaded TimeSeries: %d points  freq=%s  range=%s – %s",
            len(self._series),
            self.frequency,
            str(self._series.start_time())[:10],
            str(self._series.end_time())[:10],
        )
        return self

    # ------------------------------------------------------------------
    # Train / validation split
    # ------------------------------------------------------------------

    def _split(self, train_split: float = 0.85):
        n = len(self._series)
        split_idx = max(1, int(n * train_split))
        self._train_series = self._series[:split_idx]
        self._val_series = self._series[split_idx:]
        logger.info(
            "Train: %d points  Val: %d points", len(self._train_series), len(self._val_series)
        )

    # ------------------------------------------------------------------
    # Fit
    # ------------------------------------------------------------------

    def fit(self, train_split: float = 0.85) -> "DartsPredictor":
        """
        Fit each requested model on the training portion of the series.

        Parameters
        ----------
        train_split : float
            Fraction of the series used for training (rest = validation).

        Returns
        -------
        self
        """
        if self._series is None:
            raise RuntimeError("Call load_data() before fit().")

        self._split(train_split)

        for name in self.models:
            if name not in self._registry:
                logger.warning("Model '%s' not found in registry – skipping.", name)
                continue

            t0 = time.perf_counter()
            try:
                model = self._registry[name]()
                model.fit(self._train_series)
                self._fitted_models[name] = model
                elapsed = (time.perf_counter() - t0) * 1000
                logger.info("Fitted %-28s in %6.0f ms", name, elapsed)
            except Exception as exc:
                elapsed = (time.perf_counter() - t0) * 1000
                logger.error("Failed to fit '%s': %s", name, exc, exc_info=True)
                # Store sentinel so predict() can return a failed result
                self._fitted_models[name] = None

        return self

    # ------------------------------------------------------------------
    # Internal: extract quantile arrays from a forecast
    # ------------------------------------------------------------------

    def _extract_quantiles(self, forecast, model_name: str) -> Dict[str, Dict[str, List[float]]]:
        """
        Return a dict keyed by level string ("0.50", "0.80", "0.95") with
        "lower" and "upper" lists of floats.
        """
        ci: Dict[str, Dict[str, List[float]]] = {}

        for level in self.confidence_levels:
            alpha = 1.0 - level
            q_lo = round(alpha / 2, 4)
            q_hi = round(1.0 - alpha / 2, 4)
            level_key = f"{level:.2f}"

            try:
                if model_name == "linear_regression":
                    # LinearRegressionModel with quantile likelihood stores
                    # each quantile as a separate component named "quantile_X"
                    def _lr_quantile(q: float) -> List[float]:
                        # Try exact name first, then nearest available
                        comp_name = f"quantile_{q}"
                        try:
                            return _safe_tolist(forecast[comp_name].values())
                        except Exception:
                            # Fall back: find closest available quantile component
                            available = forecast.components.tolist()
                            quant_comps = [c for c in available if "quantile" in str(c)]
                            if not quant_comps:
                                return _safe_tolist(forecast.values()[:, 0])
                            # parse the float suffix and pick closest
                            parsed = []
                            for c in quant_comps:
                                try:
                                    parsed.append((float(str(c).split("_")[-1]), c))
                                except ValueError:
                                    pass
                            if not parsed:
                                return _safe_tolist(forecast.values()[:, 0])
                            closest = min(parsed, key=lambda x: abs(x[0] - q))[1]
                            return _safe_tolist(forecast[closest].values())

                    lower = _lr_quantile(q_lo)
                    upper = _lr_quantile(q_hi)

                else:
                    # Probabilistic forecast: sample-based quantile extraction
                    lower = _safe_tolist(
                        forecast.quantile(q_lo).values().flatten()
                    )
                    upper = _safe_tolist(
                        forecast.quantile(q_hi).values().flatten()
                    )

                ci[level_key] = {"lower": lower, "upper": upper}

            except Exception as exc:
                logger.warning(
                    "Could not extract %s CI for '%s': %s", level_key, model_name, exc
                )
                n = self.forecast_horizon
                ci[level_key] = {"lower": [np.nan] * n, "upper": [np.nan] * n}

        return ci

    # ------------------------------------------------------------------
    # Predict
    # ------------------------------------------------------------------

    def predict(self) -> Dict[str, PredictionResult]:
        """
        Generate probabilistic forecasts for all fitted models.

        Returns
        -------
        dict mapping model name -> PredictionResult
        """
        results: Dict[str, PredictionResult] = {}

        for name, model in self._fitted_models.items():
            t0 = time.perf_counter()

            if model is None:
                results[name] = PredictionResult(
                    model_name=name,
                    status="failed",
                    error_message="Model failed to fit.",
                    execution_time_ms=0.0,
                )
                continue

            try:
                if name == "linear_regression":
                    # Quantile regression: predict() returns multi-component TS
                    forecast = model.predict(n=self.forecast_horizon)
                    # Median from quantile_0.5 component
                    try:
                        median_vals = _safe_tolist(forecast["quantile_0.5"].values())
                    except Exception:
                        median_vals = _safe_tolist(forecast.values()[:, 0])
                else:
                    forecast = model.predict(
                        n=self.forecast_horizon,
                        num_samples=self.num_samples,
                    )
                    median_vals = _safe_tolist(
                        forecast.quantile(0.5).values().flatten()
                    )

                ci = self._extract_quantiles(forecast, name)
                elapsed = (time.perf_counter() - t0) * 1000

                results[name] = PredictionResult(
                    model_name=name,
                    forecast_dates=_dates_to_str(forecast.time_index),
                    forecast_values=median_vals,
                    confidence_intervals=ci,
                    execution_time_ms=elapsed,
                    status="success",
                )
                logger.info("Predicted %-28s in %6.0f ms", name, elapsed)

            except Exception as exc:
                elapsed = (time.perf_counter() - t0) * 1000
                logger.error("Predict failed for '%s': %s", name, exc, exc_info=True)
                results[name] = PredictionResult(
                    model_name=name,
                    status="failed",
                    error_message=str(exc),
                    execution_time_ms=elapsed,
                )

        return results

    # ------------------------------------------------------------------
    # Back-test on validation set
    # ------------------------------------------------------------------

    def _compute_backtest(self, name: str, model) -> tuple:
        """
        Re-fit on training set, predict validation horizon, compute metrics.
        Returns (backtest_dates, backtest_values, metrics_dict).
        """
        from darts.metrics import mae, rmse, mape

        if self._val_series is None or len(self._val_series) == 0:
            return [], [], {"MAE": None, "RMSE": None, "MAPE": None}

        val_len = len(self._val_series)

        if name == "linear_regression":
            bt_forecast = model.predict(n=val_len)
            try:
                bt_vals = _safe_tolist(bt_forecast["quantile_0.5"].values())
            except Exception:
                bt_vals = _safe_tolist(bt_forecast.values()[:, 0])
            # Build a simple TimeSeries for metric computation
            from darts import TimeSeries as TS
            bt_series = TS.from_times_and_values(
                self._val_series.time_index,
                np.array(bt_vals),
            )
        else:
            bt_forecast = model.predict(n=val_len, num_samples=self.num_samples)
            bt_series = bt_forecast.quantile(0.5)
            bt_vals = _safe_tolist(bt_series.values().flatten())

        bt_dates = _dates_to_str(self._val_series.time_index)

        try:
            mae_val = float(mae(self._val_series, bt_series))
        except Exception:
            mae_val = None
        try:
            rmse_val = float(rmse(self._val_series, bt_series))
        except Exception:
            rmse_val = None
        try:
            mape_val = float(mape(self._val_series, bt_series))
        except Exception:
            mape_val = None

        metrics = {"MAE": mae_val, "RMSE": rmse_val, "MAPE": mape_val}
        return bt_dates, bt_vals, metrics

    # ------------------------------------------------------------------
    # predict_with_backtest
    # ------------------------------------------------------------------

    def predict_with_backtest(self) -> Dict[str, PredictionResult]:
        """
        Run predict() and enrich each PredictionResult with backtest data
        and accuracy metrics derived from the held-out validation window.

        Returns
        -------
        dict mapping model name -> PredictionResult
        """
        results = self.predict()

        for name, result in results.items():
            if result.status != "success":
                continue

            model = self._fitted_models.get(name)
            if model is None:
                continue

            try:
                bt_dates, bt_vals, metrics = self._compute_backtest(name, model)
                result.backtest_dates = bt_dates
                result.backtest_values = bt_vals
                result.metrics = metrics
            except Exception as exc:
                logger.warning("Backtest failed for '%s': %s", name, exc)

        return results

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self, results: Dict[str, PredictionResult]) -> Dict[str, Any]:
        """
        Return a fully JSON-serializable dictionary of all results.

        Parameters
        ----------
        results : dict[str, PredictionResult]
            Output of predict() or predict_with_backtest().

        Returns
        -------
        dict
        """
        historical_dates = []
        historical_values = []
        if self._series is not None:
            historical_dates = _dates_to_str(self._series.time_index)
            historical_values = _safe_tolist(self._series.values().flatten())

        return {
            "metadata": {
                "forecast_horizon": self.forecast_horizon,
                "frequency": self.frequency,
                "num_samples": self.num_samples,
                "confidence_levels": self.confidence_levels,
                "models_requested": self.models,
            },
            "historical": {
                "dates": historical_dates,
                "values": [round(v, 4) for v in historical_values],
            },
            "predictions": {
                name: result.to_dict() for name, result in results.items()
            },
        }

    # ------------------------------------------------------------------
    # Convenience constructor
    # ------------------------------------------------------------------

    @classmethod
    def from_csv(
        cls,
        csv_path: str,
        date_col: str = "date",
        target_col: str = "sales_revenue",
        **kwargs,
    ) -> "DartsPredictor":
        """
        Construct a DartsPredictor and load data from a CSV file in one step.

        Parameters
        ----------
        csv_path : str
            Path to the CSV file.
        date_col : str
            Column containing dates.
        target_col : str
            Column containing the target variable.
        **kwargs
            Forwarded to DartsPredictor.__init__().

        Returns
        -------
        DartsPredictor  (data already loaded)
        """
        df = pd.read_csv(csv_path)
        predictor = cls(**kwargs)
        predictor.load_data(df, date_col=date_col, target_col=target_col)
        return predictor
