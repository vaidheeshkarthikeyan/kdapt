"""
fan_chart.py
------------
Visualisation helpers for probabilistic forecasts.

Public API
----------
create_fan_chart_plotly      – interactive HTML fan chart (Plotly)
create_fan_chart_matplotlib  – static PNG fan chart (Matplotlib)
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
MODEL_COLORS: Dict[str, str] = {
    "exponential_smoothing": "#1f77b4",
    "arima":                  "#ff7f0e",
    "prophet":                "#2ca02c",
    "linear_regression":      "#9467bd",
    "ensemble":               "#d62728",
    "default":                "#17becf",
}

# Opacity levels for each CI band (widest → narrowest)
_BAND_CONFIG = [
    ("0.95", 0.12, "95%"),
    ("0.80", 0.22, "80%"),
    ("0.50", 0.38, "50%"),
]

# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _model_color(name: str) -> str:
    return MODEL_COLORS.get(name, MODEL_COLORS["default"])


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    """Convert a #rrggbb hex string to an rgba() CSS string."""
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _safe_list(val) -> List[float]:
    """Ensure value is a plain Python list of floats."""
    if val is None:
        return []
    return [float(v) for v in val]


# ---------------------------------------------------------------------------
# Plotly fan chart
# ---------------------------------------------------------------------------

def create_fan_chart_plotly(
    historical_series,
    predictions: Dict,
    title: str = "Sales Revenue Forecast",
    show_models: Optional[List[str]] = None,
    output_path: Optional[str] = None,
    show: bool = False,
):
    """
    Build an interactive Plotly fan chart for one or more model forecasts.

    Parameters
    ----------
    historical_series : darts TimeSeries
        The observed history shown in every panel.
    predictions : dict[str, PredictionResult]
        Output of DartsPredictor.predict_with_backtest() (or predict()).
    title : str
        Chart title.
    show_models : list[str] | None
        Subset of model names to include. None → include all successful ones.
    output_path : str | None
        If provided, writes an HTML file to this path.
    show : bool
        If True, opens the chart in the default browser immediately.

    Returns
    -------
    plotly.graph_objects.Figure
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    # ------------------------------------------------------------------ data
    hist_dates = [str(d)[:10] for d in historical_series.time_index]
    hist_values = historical_series.values().flatten().tolist()

    successful = {
        name: res
        for name, res in predictions.items()
        if res.status == "success"
    }
    if show_models:
        successful = {k: v for k, v in successful.items() if k in show_models}

    if not successful:
        logger.warning("No successful predictions to plot.")

    n_models = max(1, len(successful))

    # ---------------------------------------------------------------- layout
    fig = go.Figure()

    # Vertical divider line between history and forecast
    split_date = hist_dates[-1] if hist_dates else None

    # We build one "layer" of traces per model and use updatemenus (buttons)
    # to toggle model visibility.

    ALL_TRACES: Dict[str, List[int]] = {}   # model_name -> list of trace indices

    # ---- historical trace (always visible) --------------------------------
    fig.add_trace(
        go.Scatter(
            x=hist_dates,
            y=hist_values,
            mode="lines",
            name="Historical",
            line=dict(color="#4a4a4a", width=2.5),
            showlegend=True,
            legendgroup="historical",
        )
    )

    for model_name, result in successful.items():
        color = _model_color(model_name)
        trace_indices: List[int] = []

        forecast_dates = result.forecast_dates
        forecast_values = _safe_list(result.forecast_values)
        ci = result.confidence_intervals

        # Backtest (in-sample validation window) – dashed
        if result.backtest_dates:
            bt_trace = go.Scatter(
                x=result.backtest_dates,
                y=_safe_list(result.backtest_values),
                mode="lines",
                name=f"{model_name} backtest",
                line=dict(color=color, width=1.5, dash="dot"),
                legendgroup=model_name,
                showlegend=True,
                opacity=0.7,
            )
            idx = len(fig.data)
            fig.add_trace(bt_trace)
            trace_indices.append(idx)

        # Confidence bands (widest first so fills layer correctly) ----------
        for level_key, opacity, label in _BAND_CONFIG:
            if level_key not in ci:
                continue
            lower = _safe_list(ci[level_key]["lower"])
            upper = _safe_list(ci[level_key]["upper"])
            if not lower or not upper:
                continue

            rgba_fill = _hex_to_rgba(color, opacity)

            # Lower bound trace (invisible line – anchor for tonexty)
            lower_idx = len(fig.data)
            fig.add_trace(
                go.Scatter(
                    x=forecast_dates,
                    y=lower,
                    mode="lines",
                    line=dict(width=0),
                    showlegend=False,
                    legendgroup=model_name,
                    name=f"{model_name} {label} lower",
                    hoverinfo="skip",
                )
            )
            trace_indices.append(lower_idx)

            # Upper bound trace – fills between this and previous trace
            upper_idx = len(fig.data)
            fig.add_trace(
                go.Scatter(
                    x=forecast_dates,
                    y=upper,
                    mode="lines",
                    line=dict(width=0),
                    fill="tonexty",
                    fillcolor=rgba_fill,
                    showlegend=(level_key == "0.95"),
                    legendgroup=model_name,
                    name=f"{model_name} {label} CI",
                    hovertemplate=(
                        f"<b>{model_name}</b><br>"
                        "Date: %{x}<br>"
                        f"{label} upper: %{{y:,.0f}}<extra></extra>"
                    ),
                )
            )
            trace_indices.append(upper_idx)

        # Median forecast line (bold, solid) ---------------------------------
        median_idx = len(fig.data)
        fig.add_trace(
            go.Scatter(
                x=forecast_dates,
                y=forecast_values,
                mode="lines+markers",
                name=model_name,
                line=dict(color=color, width=3),
                marker=dict(size=5, color=color),
                legendgroup=model_name,
                showlegend=True,
                hovertemplate=(
                    f"<b>{model_name}</b><br>"
                    "Date: %{x}<br>"
                    "Forecast: %{y:,.0f}<extra></extra>"
                ),
            )
        )
        trace_indices.append(median_idx)

        ALL_TRACES[model_name] = trace_indices

    # ---------------------------------------------------------------- layout
    # Vertical divider (annotation line) between history and forecast
    shapes = []
    if split_date:
        shapes.append(
            dict(
                type="line",
                x0=split_date,
                x1=split_date,
                y0=0,
                y1=1,
                yref="paper",
                line=dict(color="#888888", width=1.5, dash="dash"),
            )
        )

    # Model selector buttons -----------------------------------------------
    total_traces = len(fig.data)
    # Index 0 is the historical trace – always visible
    buttons = []

    # "All models" button
    all_visible = [True] * total_traces
    buttons.append(
        dict(
            label="All Models",
            method="update",
            args=[{"visible": all_visible}],
        )
    )

    for model_name, indices in ALL_TRACES.items():
        vis = [False] * total_traces
        vis[0] = True  # historical always on
        for i in indices:
            vis[i] = True
        buttons.append(
            dict(
                label=model_name.replace("_", " ").title(),
                method="update",
                args=[{"visible": vis}],
            )
        )

    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=20, family="Arial, sans-serif"),
            x=0.5,
            xanchor="center",
        ),
        xaxis=dict(
            title="Date",
            showgrid=True,
            gridcolor="#e8e8e8",
            tickformat="%b %Y",
            hoverformat="%b %d, %Y",
        ),
        yaxis=dict(
            title="Sales Revenue ($)",
            showgrid=True,
            gridcolor="#e8e8e8",
            tickformat="$,.0f",
        ),
        plot_bgcolor="#fafafa",
        paper_bgcolor="#ffffff",
        legend=dict(
            orientation="v",
            yanchor="top",
            y=1.0,
            xanchor="left",
            x=1.01,
            bgcolor="rgba(255,255,255,0.9)",
            bordercolor="#dddddd",
            borderwidth=1,
        ),
        hovermode="x unified",
        shapes=shapes,
        updatemenus=[
            dict(
                type="buttons",
                direction="right",
                x=0.5,
                xanchor="center",
                y=1.12,
                yanchor="top",
                buttons=buttons,
                showactive=True,
                bgcolor="#f0f0f0",
                bordercolor="#cccccc",
                font=dict(size=12),
            )
        ],
        annotations=[
            dict(
                text="Forecast start",
                x=split_date,
                y=1.01,
                yref="paper",
                xanchor="left",
                showarrow=False,
                font=dict(size=11, color="#888888"),
            )
        ] if split_date else [],
        margin=dict(l=80, r=200, t=120, b=80),
        height=580,
    )

    if output_path:
        fig.write_html(output_path, include_plotlyjs="cdn")
        logger.info("Saved Plotly fan chart to: %s", output_path)

    if show:
        fig.show()

    return fig


# ---------------------------------------------------------------------------
# Matplotlib fan chart
# ---------------------------------------------------------------------------

def create_fan_chart_matplotlib(
    historical_series,
    predictions: Dict,
    title: str = "Sales Revenue Forecast",
    show_models: Optional[List[str]] = None,
    output_path: Optional[str] = None,
    show: bool = False,
):
    """
    Build a static Matplotlib fan chart.

    Parameters
    ----------
    historical_series : darts TimeSeries
        The observed history.
    predictions : dict[str, PredictionResult]
        Output of DartsPredictor.predict_with_backtest() (or predict()).
    title : str
        Overall figure title.
    show_models : list[str] | None
        Subset of models to plot. None → all successful ones.
    output_path : str | None
        Path to save a PNG. If None, the figure is not saved automatically.
    show : bool
        If True, calls plt.show().

    Returns
    -------
    matplotlib.figure.Figure
    """
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import pandas as pd

    hist_dates = pd.to_datetime([str(d)[:10] for d in historical_series.time_index])
    hist_values = historical_series.values().flatten().tolist()

    successful = {
        name: res
        for name, res in predictions.items()
        if res.status == "success"
    }
    if show_models:
        successful = {k: v for k, v in successful.items() if k in show_models}

    n_models = max(1, len(successful))
    cols = min(2, n_models)
    rows = (n_models + cols - 1) // cols

    fig, axes = plt.subplots(
        rows,
        cols,
        figsize=(8 * cols, 5 * rows),
        squeeze=False,
        facecolor="#f8f9fa",
    )
    fig.suptitle(title, fontsize=16, fontweight="bold", y=1.01)

    ax_list = [axes[r][c] for r in range(rows) for c in range(cols)]

    for ax_idx, (model_name, result) in enumerate(successful.items()):
        ax = ax_list[ax_idx]
        color = _model_color(model_name)

        ax.set_facecolor("#fdfdfd")
        for spine in ax.spines.values():
            spine.set_edgecolor("#dddddd")

        # Historical
        ax.plot(
            hist_dates,
            hist_values,
            color="#4a4a4a",
            linewidth=2.2,
            label="Historical",
            zorder=4,
        )

        forecast_dates = pd.to_datetime(result.forecast_dates)
        forecast_values = _safe_list(result.forecast_values)
        ci = result.confidence_intervals

        # Backtest
        if result.backtest_dates:
            ax.plot(
                pd.to_datetime(result.backtest_dates),
                _safe_list(result.backtest_values),
                color=color,
                linewidth=1.6,
                linestyle=":",
                label="Backtest",
                zorder=3,
                alpha=0.8,
            )

        # Confidence bands (widest first)
        alpha_map = {"0.95": 0.15, "0.80": 0.25, "0.50": 0.40}
        for level_key, label in [("0.95", "95% CI"), ("0.80", "80% CI"), ("0.50", "50% CI")]:
            if level_key not in ci:
                continue
            lower = _safe_list(ci[level_key]["lower"])
            upper = _safe_list(ci[level_key]["upper"])
            if not lower or not upper:
                continue
            alpha = alpha_map.get(level_key, 0.2)
            ax.fill_between(
                forecast_dates,
                lower,
                upper,
                alpha=alpha,
                color=color,
                label=label,
                zorder=2,
            )

        # Median line
        ax.plot(
            forecast_dates,
            forecast_values,
            color=color,
            linewidth=2.8,
            label=f"{model_name.replace('_', ' ').title()} forecast",
            marker="o",
            markersize=4,
            zorder=5,
        )

        # Divider
        if len(hist_dates):
            ax.axvline(
                x=hist_dates[-1],
                color="#aaaaaa",
                linewidth=1.2,
                linestyle="--",
                zorder=1,
            )
            ax.text(
                hist_dates[-1],
                ax.get_ylim()[1] if ax.get_ylim()[1] != 0 else 1,
                "  forecast start",
                fontsize=8,
                color="#999999",
                va="top",
            )

        # Metrics annotation
        m = result.metrics
        metric_lines = []
        if m.get("MAE") is not None:
            metric_lines.append(f"MAE:  ${m['MAE']:,.0f}")
        if m.get("RMSE") is not None:
            metric_lines.append(f"RMSE: ${m['RMSE']:,.0f}")
        if m.get("MAPE") is not None:
            metric_lines.append(f"MAPE: {m['MAPE']:.1f}%")
        if metric_lines:
            ax.text(
                0.02,
                0.97,
                "\n".join(metric_lines),
                transform=ax.transAxes,
                fontsize=8,
                verticalalignment="top",
                bbox=dict(
                    boxstyle="round,pad=0.4",
                    facecolor="white",
                    alpha=0.8,
                    edgecolor="#cccccc",
                ),
            )

        ax.set_title(
            model_name.replace("_", " ").title(),
            fontsize=13,
            fontweight="semibold",
            pad=8,
        )
        ax.set_xlabel("Date", fontsize=10)
        ax.set_ylabel("Sales Revenue ($)", fontsize=10)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=30, ha="right")
        ax.yaxis.set_major_formatter(
            plt.FuncFormatter(lambda x, _: f"${x:,.0f}")
        )
        ax.grid(True, color="#eeeeee", linewidth=0.8, zorder=0)
        ax.legend(loc="upper left", fontsize=8, framealpha=0.9)

    # Hide unused subplots
    for extra_idx in range(len(successful), len(ax_list)):
        ax_list[extra_idx].set_visible(False)

    fig.tight_layout(pad=2.0)

    if output_path:
        fig.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="#f8f9fa")
        logger.info("Saved Matplotlib fan chart to: %s", output_path)

    if show:
        plt.show()

    return fig
