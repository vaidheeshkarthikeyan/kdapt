"""
Machine Learning Models for Forecasting

This module contains implementations of various forecasting models:
- SARIMA: Seasonal AutoRegressive Integrated Moving Average
- LSTM: Long Short-Term Memory Neural Network
- Prophet: Facebook Prophet
- XGBoost: Extreme Gradient Boosting
- MovingAverage: Exponential Weighted Moving Average
- Ensemble: Combination of multiple models
"""

from .forecasting import (
    BaseForecaster,
    SARIMAForecaster,
    LSTMForecaster,
    ProphetForecaster,
    XGBoostForecaster,
    MovingAverageForecaster,
    EnsembleForecaster,
    create_forecasters
)

__all__ = [
    'BaseForecaster',
    'SARIMAForecaster',
    'LSTMForecaster',
    'ProphetForecaster',
    'XGBoostForecaster',
    'MovingAverageForecaster',
    'EnsembleForecaster',
    'create_forecasters'
]