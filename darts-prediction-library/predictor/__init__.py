"""
predictor package
-----------------
Public API surface for the darts-prediction-library.

Exports
-------
DartsPredictor   – main forecasting class
PredictionResult – result dataclass
create_fan_chart_plotly      – interactive HTML fan chart
create_fan_chart_matplotlib  – static PNG fan chart
"""

from .darts_predictor import DartsPredictor, PredictionResult
from .fan_chart import create_fan_chart_plotly, create_fan_chart_matplotlib

__all__ = [
    "DartsPredictor",
    "PredictionResult",
    "create_fan_chart_plotly",
    "create_fan_chart_matplotlib",
]
