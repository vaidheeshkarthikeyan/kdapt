"""
Wren Prediction Service

A gRPC-based microservice for machine learning forecasting and predictions.
Provides advanced time series forecasting using multiple ML models including
SARIMA, LSTM, Prophet, XGBoost, and ensemble methods.
"""

__version__ = "1.0.0"
__author__ = "Wren AI Team"
__description__ = "gRPC Prediction Service for Time Series Forecasting"

from .config import settings
from .logger import logger