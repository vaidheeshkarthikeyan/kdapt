import asyncio
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# ML libraries
from statsmodels.tsa.statespace.sarimax import SARIMAX
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
from prophet import Prophet

from ..logger import logger
from ..config import settings


class BaseForecaster(ABC):
    """Abstract base class for all forecasting models"""
    
    def __init__(self, name: str):
        self.name = name
        self.is_fitted = False
        self.model = None
        self.scaler = None
        self.last_training_date = None  # Store the last date from training data
        self.raw_last_date = None       # Store the last RAW date from input data
        
    @abstractmethod
    async def fit(self, df: pd.DataFrame, date_col: str, target_col: str) -> None:
        """Fit the model to historical data"""
        pass
    
    @abstractmethod
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        """Generate predictions for future periods. If horizon_dates is provided, use it for the returned dates."""
        pass
    
 
    def calculate_metrics(self, y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
        """Calculate model performance metrics"""
        try:
            mae = mean_absolute_error(y_true, y_pred)
            mse = mean_squared_error(y_true, y_pred)
            rmse = np.sqrt(mse)
            mape = np.mean(np.abs((y_true - y_pred) / y_true)) * 100
            
            return {
                'MAE': mae,
                'MSE': mse,
                'RMSE': rmse,
                'MAPE': mape
            }
        except Exception as e:
            logger.error(f"Error calculating metrics for {self.name}: {e}")
            return {'MAE': 0.0, 'MSE': 0.0, 'RMSE': 0.0, 'MAPE': 0.0}


class SARIMAForecaster(BaseForecaster):
    """SARIMA forecasting model"""
    
    def __init__(self):
        super().__init__("SARIMA")
        self.order = (1, 1, 1)
        self.seasonal_order = (1, 1, 1, 12)
        
    async def fit(self, df: pd.DataFrame, date_col: str, target_col: str) -> None:
        try:
            # Validate input data
            if date_col not in df.columns:
                raise ValueError(f"Date column '{date_col}' not found in dataframe")
            if target_col not in df.columns:
                raise ValueError(f"Target column '{target_col}' not found in dataframe")

            # Clean and prepare data
            df_clean = df.copy()
            df_clean[date_col] = pd.to_datetime(df_clean[date_col])

            # Convert target column to numeric, handling objects and strings
            df_clean[target_col] = pd.to_numeric(df_clean[target_col], errors='coerce')

            # Remove rows with NaN values in target column
            df_clean = df_clean.dropna(subset=[target_col])

            if len(df_clean) < 2:
                raise ValueError(f"Insufficient data: only {len(df_clean)} valid rows after cleaning")

            # Capture RAW last observation date from input dataframe
            self.raw_last_date = df_clean[date_col].max()

            # Prepare time series data with proper datetime index - NO RESAMPLING
            df_clean = df_clean.set_index(date_col).sort_index()
            df_ts = df_clean[target_col]

            # Ensure numeric dtype for statsmodels
            df_ts = df_ts.astype(float)

            # Remove any remaining NaN values
            df_ts = df_ts.dropna()

            # Data sufficiency check - need enough points for SARIMA
            min_points_needed = max(10, self.seasonal_order[3] * 2)  # At least 2 seasonal cycles
            if len(df_ts) < min_points_needed:
                raise ValueError(f"SARIMA requires at least {min_points_needed} data points for reliable forecasting. Current: {len(df_ts)} points. Consider using simpler models like Moving Average.")

            # Detect data frequency and adjust seasonal parameters
            time_diff = df_ts.index[1] - df_ts.index[0] if len(df_ts) > 1 else pd.Timedelta(days=1)
            if time_diff <= pd.Timedelta(days=1):
                # Daily data - use weekly seasonality (7 days)
                seasonal_period = 7
                logger.info(f"SARIMA: Detected daily data, using weekly seasonality (period={seasonal_period})")
            else:
                # Longer intervals - use smaller seasonal period
                seasonal_period = min(4, len(df_ts) // 3)
                logger.info(f"SARIMA: Detected longer intervals, using seasonal period={seasonal_period}")

            # Update seasonal order with detected period
            self.seasonal_order = (1, 1, 1, seasonal_period)

            # Fit SARIMA model with adaptive parameters
            self.model = SARIMAX(
                df_ts,
                order=self.order,
                seasonal_order=self.seasonal_order,
                enforce_stationarity=False,
                enforce_invertibility=False
            )
            # Create a lambda to properly pass kwargs to fit method
            fit_func = lambda: self.model.fit(disp=False)
            self.fitted_model = await asyncio.get_event_loop().run_in_executor(
                None, fit_func
            )
            self.is_fitted = True
            self.last_training_date = df_ts.index[-1]
            logger.info(f"{self.name} model fitted successfully")
            
        except Exception as e:
            # Include traceback for clearer diagnostics
            logger.exception(f"Error fitting {self.name}")
            raise
    
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        if not self.is_fitted:
            raise ValueError(f"{self.name} model not fitted")

        try:
            forecast = await asyncio.get_event_loop().run_in_executor(
                None, self.fitted_model.forecast, periods
            )

            # Generate future dates if not provided
            if horizon_dates is None or len(horizon_dates) == 0:
                # Detect the frequency from the training data
                last_date = self.last_training_date
                time_diff = pd.infer_freq(self.fitted_model.model.data.dates) or 'D'

                # Generate future dates based on detected frequency
                future_dates = pd.date_range(
                    start=last_date + pd.Timedelta(days=1),
                    periods=periods,
                    freq='D'  # Default to daily
                )
                dates = future_dates.strftime('%Y-%m-%d').tolist()
                logger.info(f"SARIMA: Generated {len(dates)} future dates starting from {dates[0] if dates else 'N/A'}")
            else:
                dates = horizon_dates[:periods]  # Ensure we don't exceed requested periods

            # Ensure forecast values are reasonable (not extreme outliers)
            forecast_values = forecast.values
            if len(forecast_values) > 0:
                # Simple outlier detection - cap extreme values
                data_mean = self.fitted_model.model.data.endog.mean()
                data_std = self.fitted_model.model.data.endog.std()
                upper_bound = data_mean + 3 * data_std
                lower_bound = max(0, data_mean - 3 * data_std)  # Don't go negative for most metrics

                forecast_values = np.clip(forecast_values, lower_bound, upper_bound)
                logger.info(f"SARIMA: Forecast range {forecast_values.min():.2f} to {forecast_values.max():.2f}")

            return forecast_values, dates

        except Exception as e:
            logger.error(f"Error predicting with {self.name}: {e}")
            import traceback
            logger.error(f"SARIMA prediction traceback: {traceback.format_exc()}")
            return np.zeros(periods), []


class LSTMForecaster(BaseForecaster):
    """LSTM neural network forecasting model"""
    
    def __init__(self):
        super().__init__("LSTM")
        self.lookback_window = 3
        self.epochs = 100
        
    async def fit(self, df: pd.DataFrame, date_col: str, target_col: str) -> None:
        try:
            # Validate input data
            if date_col not in df.columns:
                raise ValueError(f"Date column '{date_col}' not found in dataframe")
            if target_col not in df.columns:
                raise ValueError(f"Target column '{target_col}' not found in dataframe")

            # Clean and prepare data
            df_clean = df.copy()
            df_clean[date_col] = pd.to_datetime(df_clean[date_col])

            # Convert target column to numeric, handling objects and strings
            df_clean[target_col] = pd.to_numeric(df_clean[target_col], errors='coerce')

            # Remove rows with NaN values in target column
            df_clean = df_clean.dropna(subset=[target_col])

            if len(df_clean) < self.lookback_window + 1:
                raise ValueError(f"Insufficient data: only {len(df_clean)} valid rows after cleaning, need at least {self.lookback_window + 1}")

            # Capture RAW last observation date from input dataframe for Daily alignment
            self.raw_last_date = pd.to_datetime(df_clean[date_col]).max()

            # Prepare time series data with proper datetime index
            df_clean = df_clean.set_index(date_col)
            df_ts = df_clean[target_col].resample('M').sum()

            # Ensure numeric dtype and remove NaN values
            df_ts = df_ts.astype(float).dropna()

            if len(df_ts) < self.lookback_window + 1:
                raise ValueError(f"Insufficient data after resampling: only {len(df_ts)} periods, need at least {self.lookback_window + 1}")

            values = df_ts.values.reshape(-1, 1)
            
            # Scale data
            self.scaler = MinMaxScaler()
            scaled_values = self.scaler.fit_transform(values)
            
            # Create sequences for LSTM
            X, y = self._create_sequences(scaled_values, self.lookback_window)
            
            # Build and train LSTM model
            self.model = Sequential([
                LSTM(50, activation='relu', input_shape=(self.lookback_window, 1)),
                Dense(1)
            ])
            self.model.compile(optimizer='adam', loss='mse')
            
            await asyncio.get_event_loop().run_in_executor(
                None, self.model.fit, X, y, self.epochs, 0
            )
            
            self.last_sequence = scaled_values[-self.lookback_window:]
            self.is_fitted = True
            self.last_training_date = df_ts.index[-1]
            logger.info(f"{self.name} model fitted successfully")
            
        except Exception as e:
            logger.error(f"Error fitting {self.name}: {e}")
            raise
    
    def _create_sequences(self, data: np.ndarray, lookback: int) -> Tuple[np.ndarray, np.ndarray]:
        X, y = [], []
        for i in range(lookback, len(data)):
            X.append(data[i-lookback:i])
            y.append(data[i])
        return np.array(X), np.array(y)
    
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        if not self.is_fitted:
            raise ValueError(f"{self.name} model not fitted")
            
        try:
            predictions = []
            current_sequence = self.last_sequence.copy()
            
            for _ in range(periods):
                # Reshape for prediction
                input_seq = current_sequence.reshape(1, self.lookback_window, 1)
                
                # Predict next value
                pred = await asyncio.get_event_loop().run_in_executor(
                    None, self.model.predict, input_seq, 0
                )
                
                predictions.append(pred[0, 0])
                
                # Update sequence for next prediction
                current_sequence = np.append(current_sequence[1:], pred[0, 0])
            
            # Inverse transform predictions
            predictions_array = np.array(predictions).reshape(-1, 1)
            predictions_scaled = self.scaler.inverse_transform(predictions_array).flatten()
            
            dates = horizon_dates
            
            return predictions_scaled, dates
            
        except Exception as e:
            logger.error(f"Error predicting with {self.name}: {e}")
            return np.zeros(periods), []


class ProphetForecaster(BaseForecaster):
    """Facebook Prophet forecasting model"""
    
    def __init__(self):
        super().__init__("Prophet")
        
    async def fit(self, df: pd.DataFrame, date_col: str, target_col: str) -> None:
        try:
            # Validate input data
            if date_col not in df.columns:
                raise ValueError(f"Date column '{date_col}' not found in dataframe")
            if target_col not in df.columns:
                raise ValueError(f"Target column '{target_col}' not found in dataframe")

            # Clean and prepare data
            df_clean = df.copy()
            df_clean[date_col] = pd.to_datetime(df_clean[date_col])

            # Convert target column to numeric, handling objects and strings
            df_clean[target_col] = pd.to_numeric(df_clean[target_col], errors='coerce')

            # Remove rows with NaN values in target column
            df_clean = df_clean.dropna(subset=[target_col])

            # Data sufficiency check for Prophet
            min_points_needed = 14  # Prophet needs at least 2 weeks of data
            if len(df_clean) < min_points_needed:
                raise ValueError(f"Prophet requires at least {min_points_needed} data points for reliable forecasting. Current: {len(df_clean)} points. Consider using Moving Average for small datasets.")

            # Prepare Prophet dataframe with clean data
            df_prophet = df_clean[[date_col, target_col]].rename(
                columns={date_col: 'ds', target_col: 'y'}
            )

            # Ensure y column is float and non-negative (Prophet works better with positive values)
            df_prophet['y'] = df_prophet['y'].astype(float)

            # Add small constant if data contains zeros (Prophet can handle zeros but sometimes struggles)
            if (df_prophet['y'] == 0).any():
                df_prophet['y'] = df_prophet['y'] + 0.01
                logger.info("Prophet: Added small constant to zero values for better modeling")

            # Intelligent seasonality detection based on data characteristics
            date_range = df_prophet['ds'].max() - df_prophet['ds'].min()
            data_points = len(df_prophet)

            # Determine seasonality based on data span and frequency
            if date_range >= pd.Timedelta(days=365) and data_points >= 365:
                # Yearly data - enable yearly seasonality
                daily_seasonality = True if data_points >= 60 else False
                weekly_seasonality = True if data_points >= 14 else False
                yearly_seasonality = True
                logger.info("Prophet: Detected yearly data span - enabling full seasonality")
            elif date_range >= pd.Timedelta(days=30) and data_points >= 30:
                # Monthly+ data - enable daily and weekly
                daily_seasonality = False  # Too noisy for short periods
                weekly_seasonality = True if data_points >= 14 else False
                yearly_seasonality = False
                logger.info("Prophet: Detected monthly data span - enabling weekly seasonality")
            else:
                # Short data - minimal seasonality
                daily_seasonality = False
                weekly_seasonality = False
                yearly_seasonality = False
                logger.info("Prophet: Detected short data span - disabling seasonality for stability")

            # Fit Prophet model with adaptive seasonality
            self.model = Prophet(
                daily_seasonality=daily_seasonality,
                weekly_seasonality=weekly_seasonality,
                yearly_seasonality=yearly_seasonality,
                interval_width=0.95,
                changepoint_prior_scale=0.05,  # More conservative changepoint detection
                seasonality_mode='additive'  # More stable than multiplicative for most cases
            )

            await asyncio.get_event_loop().run_in_executor(
                None, self.model.fit, df_prophet
            )

            self.is_fitted = True
            self.last_training_date = df_clean[date_col].max()
            # Capture RAW last observation date from input dataframe
            self.raw_last_date = pd.to_datetime(df_clean[date_col]).max()
            logger.info(f"{self.name} model fitted successfully")

        except Exception as e:
            logger.error(f"Error fitting {self.name}: {e}")
            raise
    
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        if not self.is_fitted:
            raise ValueError(f"{self.name} model not fitted")

        try:
            # Create future dates if not provided
            if horizon_dates is None or len(horizon_dates) == 0:
                # Detect frequency from training data for more accurate future dates
                training_dates = self.model.history['ds']
                if len(training_dates) > 1:
                    time_diff = (training_dates.iloc[-1] - training_dates.iloc[-2])
                    if time_diff <= pd.Timedelta(days=1.5):
                        freq = 'D'  # Daily data
                    elif time_diff <= pd.Timedelta(days=7.5):
                        freq = 'W'  # Weekly data
                    else:
                        freq = 'M'  # Monthly or longer
                else:
                    freq = 'D'  # Default to daily

                logger.info(f"Prophet: Detected frequency '{freq}' for future date generation")

                # Generate future dates based on detected frequency
                future = self.model.make_future_dataframe(periods=periods, freq=freq)
                df_future = future.tail(periods)
            else:
                # Use provided horizon dates
                df_future = pd.DataFrame({'ds': pd.to_datetime(horizon_dates[:periods])})

            # Ensure we have the right number of periods
            if len(df_future) != periods:
                # Fallback: create future dataframe with daily frequency (most common)
                logger.warning(f"Prophet: Expected {periods} future dates, got {len(df_future)}. Using daily fallback.")
                future = self.model.make_future_dataframe(periods=periods, freq='D')
                df_future = future.tail(periods)

            # Make predictions
            forecast = await asyncio.get_event_loop().run_in_executor(
                None, self.model.predict, df_future
            )

            predictions = forecast['yhat'].values

            # Ensure predictions are reasonable (remove extreme outliers)
            if len(predictions) > 0:
                # Get training data statistics for bounds checking
                training_values = self.model.history['y']
                data_mean = training_values.mean()
                data_std = training_values.std()
                data_min = training_values.min()
                data_max = training_values.max()

                # Set reasonable bounds (more conservative than SARIMA)
                upper_bound = min(data_max * 1.5, data_mean + 2 * data_std)
                lower_bound = max(data_min * 0.5, data_mean - 2 * data_std, 0)

                # Clip extreme predictions
                original_range = f"{predictions.min():.2f} to {predictions.max():.2f}"
                predictions = np.clip(predictions, lower_bound, upper_bound)
                final_range = f"{predictions.min():.2f} to {predictions.max():.2f}"

                logger.info(f"Prophet: Predictions clipped from [{original_range}] to [{final_range}]")

            # Return the dates in the correct format
            forecast_dates = df_future['ds'].dt.strftime('%Y-%m-%d').tolist()

            return predictions, forecast_dates

        except Exception as e:
            logger.error(f"Error predicting with {self.name}: {e}")
            return np.zeros(periods), []


class XGBoostForecaster(BaseForecaster):
    """XGBoost forecasting model"""
    
    def __init__(self):
        super().__init__("XGBoost")
        self.n_lags = 3
        
    async def fit(self, df: pd.DataFrame, date_col: str, target_col: str) -> None:
        try:
            # Validate input data
            if date_col not in df.columns:
                raise ValueError(f"Date column '{date_col}' not found in dataframe")
            if target_col not in df.columns:
                raise ValueError(f"Target column '{target_col}' not found in dataframe")

            # Clean and prepare data
            df_clean = df.copy()
            df_clean[date_col] = pd.to_datetime(df_clean[date_col])

            # Convert target column to numeric, handling objects and strings
            df_clean[target_col] = pd.to_numeric(df_clean[target_col], errors='coerce')

            # Remove rows with NaN values in target column
            df_clean = df_clean.dropna(subset=[target_col])

            if len(df_clean) < 2:
                raise ValueError(f"Insufficient data: only {len(df_clean)} valid rows after cleaning")

            # Prepare time series data - use daily data instead of monthly resampling
            df_sorted = df_clean.sort_values(date_col).copy()
            # Capture RAW last observation date from input dataframe
            self.raw_last_date = pd.to_datetime(df_sorted[date_col]).max()
            df_sorted['target'] = df_sorted[target_col].astype(float)
            logger.debug(f"{self.name}: len(df_sorted)={len(df_sorted)} > 100, checking len_1")
            # Only resample if we have too many data points (>100)
            if len(df_sorted) > 100:
                logger.debug(f"{self.name}: len(df_sorted)={len(df_sorted)} > 100, resampling to daily")
                # After resampling, the column is already named 'target'
                df_ts = (
                    df_sorted
                    .set_index(date_col)['target']
                    .resample('D').mean()
                    .rename('target')
                    .reset_index()
                )
                nn = int(df_ts['target'].notna().sum())
                logger.debug(f"{self.name}: after resample len(df_ts)={len(df_ts)}, non_null_target={nn}")
            else:
                df_ts = df_sorted[[date_col, target_col]].copy()
                df_ts['target'] = df_ts[target_col]
            
            # Ensure we have enough data points for lag features
            if len(df_ts) < self.n_lags + 1:
                logger.warning(f"Not enough data points ({len(df_ts)}) for {self.n_lags} lags")
                self.n_lags = max(1, len(df_ts) - 1)
            
            # Create lag features
            for lag in range(1, self.n_lags + 1):
                df_ts[f'lag_{lag}'] = df_ts['target'].shift(lag)
            
            # Remove rows with NaN values
            df_ts.dropna(inplace=True)
            
            # Check if we have any data left after creating lags
            if len(df_ts) == 0:
                raise ValueError("No data remaining after creating lag features")
            
            # Prepare features and target
            feature_cols = [f'lag_{i}' for i in range(1, self.n_lags + 1)]
            X = df_ts[feature_cols].values
            y = df_ts['target'].values
            
            # Fit XGBoost model
            self.model = XGBRegressor(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42
            )
            
            fit_func = lambda: self.model.fit(X, y)
            await asyncio.get_event_loop().run_in_executor(
                None, fit_func
            )
            
            self.last_values = df_ts['target'].values[-self.n_lags:]
            self.original_data = df_ts.copy()  # Store for date generation
            self.is_fitted = True
            # Anchor future date generation to the last date actually used for training
            # df_ts consistently contains the timeline used for model fitting (either resampled or original)
            try:
                self.last_training_date = pd.to_datetime(df_ts[date_col]).max()
            except Exception:
                # Fallback: if date_col is not present (e.g., index-based), use index
                self.last_training_date = pd.to_datetime(df_ts.index).max()
            logger.info(f"{self.name} model fitted successfully")
            
        except Exception as e:
            logger.error(f"Error fitting {self.name}: {e}")
            raise
    
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        if not self.is_fitted:
            raise ValueError(f"{self.name} model not fitted")
            
        try:
            predictions = []
            current_values = self.last_values.copy()
            
            for _ in range(periods):
                # Prepare input features - ensure we have the right number of lags
                if len(current_values) >= self.n_lags:
                    input_features = current_values[-self.n_lags:].reshape(1, -1)
                else:
                    # Pad with zeros if we don't have enough values
                    padded_values = np.pad(current_values, (self.n_lags - len(current_values), 0), 'constant')
                    input_features = padded_values.reshape(1, -1)
                
                # Predict next value
                predict_func = lambda: self.model.predict(input_features)
                pred = await asyncio.get_event_loop().run_in_executor(
                    None, predict_func
                )
                
                predictions.append(pred[0])
                
                # Update values for next prediction
                current_values = np.append(current_values, pred[0])
            
            dates = horizon_dates
            
            return np.array(predictions), dates
            
        except Exception as e:
            logger.error(f"Error predicting with {self.name}: {e}")
            return np.zeros(periods), []


class MovingAverageForecaster(BaseForecaster):
    """Moving Average forecasting model"""
    
    def __init__(self, window: int = 3, method: str = 'ewma'):
        super().__init__("MovingAverage")
        self.window = window
        self.method = method
        
    async def fit(self, df: pd.DataFrame, date_col: str, target_col: str) -> None:
        try:
            # Validate input data
            if date_col not in df.columns:
                raise ValueError(f"Date column '{date_col}' not found in dataframe")
            if target_col not in df.columns:
                raise ValueError(f"Target column '{target_col}' not found in dataframe")

            # Clean and prepare data
            df_clean = df.copy()
            df_clean[date_col] = pd.to_datetime(df_clean[date_col])

            # Convert target column to numeric, handling objects and strings
            df_clean[target_col] = pd.to_numeric(df_clean[target_col], errors='coerce')

            # Remove rows with NaN values in target column
            df_clean = df_clean.dropna(subset=[target_col])

            if len(df_clean) < 1:
                raise ValueError(f"Insufficient data: only {len(df_clean)} valid rows after cleaning")

            # Capture RAW last observation date from input dataframe
            self.raw_last_date = df_clean[date_col].max()

            # Prepare time series data with proper numeric conversion
            df_clean = df_clean.set_index(date_col)
            self.series = df_clean[target_col].resample('M').sum()

            # Ensure numeric dtype and remove NaN values
            self.series = self.series.astype(float).dropna()

            if len(self.series) < 1:
                raise ValueError(f"Insufficient data after resampling: only {len(self.series)} periods")

            self.is_fitted = True
            self.last_training_date = self.series.index[-1]
            logger.info(f"{self.name} model fitted successfully")

        except Exception as e:
            logger.error(f"Error fitting {self.name}: {e}")
            raise
    
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        if not self.is_fitted:
            raise ValueError(f"{self.name} model not fitted")

        try:
            # Ensure we have enough data for window calculation
            if len(self.series) == 0:
                raise ValueError("No data available in series")

            # Adjust window size if necessary
            effective_window = min(self.window, len(self.series))

            if effective_window < 1:
                raise ValueError("Window size must be at least 1")

            if self.method == 'simple':
                rolling_mean = self.series.rolling(window=effective_window).mean()
                last_value = rolling_mean.dropna().iloc[-1] if not rolling_mean.dropna().empty else self.series.iloc[-1]
            else:  # exponential weighted moving average
                if effective_window < 1:
                    effective_window = 1
                ewm_mean = self.series.ewm(span=effective_window, adjust=False).mean()
                last_value = ewm_mean.iloc[-1] if not ewm_mean.empty else self.series.iloc[-1]

            # Ensure last_value is numeric
            if pd.isna(last_value) or not np.isfinite(last_value):
                last_value = self.series.mean()  # fallback to series mean

            predictions = np.array([float(last_value)] * periods)

            dates = horizon_dates

            return predictions, dates

        except Exception as e:
            logger.error(f"Error predicting with {self.name}: {e}")
            return np.zeros(periods), []


class EnsembleForecaster:
    """Ensemble forecasting combining multiple models"""
    
    def __init__(self, forecasters: List[BaseForecaster]):
        self.forecasters = forecasters
        self.name = "Ensemble"
        
    async def predict(self, periods: int, frequency: str = 'MS', horizon_dates: Optional[List[str]] = None) -> Tuple[np.ndarray, List[str]]:
        """Generate ensemble predictions by averaging individual model predictions"""
        try:
            all_predictions = []
            dates = horizon_dates
            
            for forecaster in self.forecasters:
                if forecaster.is_fitted:
                    pred, pred_dates = await forecaster.predict(periods, frequency, horizon_dates=horizon_dates)
                    all_predictions.append(pred)
                    if dates is None:
                        dates = pred_dates
            
            if not all_predictions:
                logger.warning("No fitted models available for ensemble")
                return np.zeros(periods), []
            
            # Calculate ensemble prediction (mean of all predictions)
            ensemble_pred = np.mean(np.vstack(all_predictions), axis=0)
            
            return ensemble_pred, dates
            
        except Exception as e:
            logger.error(f"Error in ensemble prediction: {e}")
            return np.zeros(periods), []


# Factory function to create forecasters
def create_forecasters(model_names: List[str]) -> List[BaseForecaster]:
    """Create forecaster instances based on model names"""
    forecaster_map = {
        'SARIMA': SARIMAForecaster,
        'LSTM': LSTMForecaster,
        'Prophet': ProphetForecaster,
        'XGBoost': XGBoostForecaster,
        'MovingAverage': MovingAverageForecaster
    }
    
    forecasters = []
    for name in model_names:
        if name in forecaster_map:
            forecasters.append(forecaster_map[name]())
        else:
            logger.warning(f"Unknown forecaster: {name}")
    
    return forecasters