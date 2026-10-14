import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import time
from datetime import datetime
import uuid

from ..models.forecasting import (
    SARIMAForecaster,
    ProphetForecaster,
    LSTMForecaster,
    XGBoostForecaster,
    MovingAverageForecaster,
    EnsembleForecaster,
    BaseForecaster
)
from .database import DatabaseManager

logger = logging.getLogger(__name__)

class ModelResult:
    """Container for individual model prediction results"""

    def __init__(self, model_name: str, model_version: str = "1.0.0"):
        self.result_id = str(uuid.uuid4())
        self.model_name = model_name
        self.model_version = model_version
        self.model_parameters = {}
        self.started_at = None
        self.completed_at = None
        self.execution_time_ms = 0
        self.status = "pending"
        self.prediction_values = []
        self.prediction_dates = []
        self.confidence_intervals = {}
        self.metrics = {}
        self.confidence_score = 0.0
        self.training_data_points = 0
        self.data_frequency = "D"
        self.seasonality_detected = False
        self.trend_detected = "none"
        self.error_message = None
        self.fallback_used = False
        self.fallback_reason = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "result_id": self.result_id,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "model_parameters": self.model_parameters,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "execution_time_ms": self.execution_time_ms,
            "status": self.status,
            "prediction_values": self.prediction_values,
            "prediction_dates": self.prediction_dates,
            "confidence_intervals": self.confidence_intervals,
            "metrics": self.metrics,
            "confidence_score": self.confidence_score,
            "training_data_points": self.training_data_points,
            "data_frequency": self.data_frequency,
            "seasonality_detected": self.seasonality_detected,
            "trend_detected": self.trend_detected,
            "error_message": self.error_message,
            "fallback_used": self.fallback_used,
            "fallback_reason": self.fallback_reason
        }

class ModelManager:
    """Manages model registry and parallel execution for prediction service"""

    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.model_registry = {}
        self.thread_pool = ThreadPoolExecutor(max_workers=6)
        self._initialize_models()

    def _initialize_models(self):
        """Initialize the model registry with available forecasting models"""
        try:
            self.model_registry = {
                'sarima': SARIMAForecaster,
                'prophet': ProphetForecaster,
                'lstm': LSTMForecaster,
                'xgboost': XGBoostForecaster,
                'moving_average': MovingAverageForecaster,
                'ensemble': EnsembleForecaster
            }
            logger.info(f"Initialized model registry with {len(self.model_registry)} models")
        except Exception as e:
            logger.error(f"Error initializing model registry: {e}")
            self.model_registry = {}

    def get_available_models(self) -> List[str]:
        """Return list of available model names"""
        return list(self.model_registry.keys())

    def _generate_future_dates(self, df: pd.DataFrame, date_column: str,
                             forecast_periods: int, frequency: str = 'daily') -> List[str]:
        """Generate proper future dates for predictions"""
        from datetime import datetime, timedelta
        import pandas as pd

        try:
            # Try to find the last date in the data
            if date_column in df.columns:
                # Ensure date column is datetime
                if not pd.api.types.is_datetime64_any_dtype(df[date_column]):
                    df[date_column] = pd.to_datetime(df[date_column])

                last_date = df[date_column].max()
            else:
                # Fallback to today if no date column
                last_date = datetime.now()
                logger.warning(f"Date column '{date_column}' not found, using current date")

            # Convert to datetime if it's not already
            if isinstance(last_date, str):
                last_date = pd.to_datetime(last_date)
            elif hasattr(last_date, 'to_pydatetime'):
                last_date = last_date.to_pydatetime()

            # Generate future dates based on frequency
            future_dates = []
            for i in range(1, forecast_periods + 1):
                if frequency.lower() in ['daily', 'd']:
                    future_date = last_date + timedelta(days=i)
                elif frequency.lower() in ['weekly', 'w']:
                    future_date = last_date + timedelta(weeks=i)
                elif frequency.lower() in ['monthly', 'm']:
                    # Approximate monthly as 30 days
                    future_date = last_date + timedelta(days=i * 30)
                else:
                    # Default to daily
                    future_date = last_date + timedelta(days=i)

                future_dates.append(future_date.strftime('%Y-%m-%d'))

            logger.info(f"Generated {len(future_dates)} future dates from {last_date.strftime('%Y-%m-%d')}")
            return future_dates

        except Exception as e:
            logger.error(f"Error generating future dates: {e}")
            # Fallback to period labels if date generation fails
            return [f"Period {i+1}" for i in range(forecast_periods)]

    def _run_single_model(self, model_name: str, df: pd.DataFrame,
                         target_column: str, date_column: str,
                         forecast_periods: int, frequency: str,
                         model_params: Dict) -> ModelResult:
        """Run a single model prediction (to be executed in thread pool)"""
        logger.warning(f"🚀 _run_single_model CALLED - Model: {model_name}, DataFrame shape: {df.shape}")
        result = ModelResult(model_name)
        result.started_at = datetime.now()
        result.status = "running"
        result.model_parameters = model_params
        result.training_data_points = len(df)

        try:
            # Pre-flight data validation
            validation_result = self._validate_data_for_model(df, model_name, date_column, target_column)
            if not validation_result['is_valid']:
                # Return informative error instead of failing hard
                result.status = "insufficient_data"
                result.error_message = validation_result['error_message']
                result.fallback_reason = validation_result.get('recommendation', 'Data validation failed')
                result.fallback_used = True
                logger.warning(f"Model {model_name} validation failed: {result.error_message}")
                return result

            # Get model class from registry
            model_class = self.model_registry.get(model_name)
            if not model_class:
                raise ValueError(f"Model {model_name} not found in registry")

            # Initialize model with parameters
            model_instance = model_class(**model_params)

            # Fit the model (models expect positional args: df, date_col, target_col)
            # Also handle async methods
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(model_instance.fit(df, date_column, target_column))
            finally:
                loop.close()

            # Generate predictions (also async)
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                predictions_tuple = loop.run_until_complete(model_instance.predict(forecast_periods))
                # Models return (predictions, dates) tuple
                if isinstance(predictions_tuple, tuple):
                    predictions, pred_dates = predictions_tuple
                else:
                    predictions = predictions_tuple
                    pred_dates = None
            finally:
                loop.close()

            # Extract results
            if isinstance(predictions, pd.DataFrame):
                if 'predictions' in predictions.columns:
                    result.prediction_values = predictions['predictions'].tolist()
                elif target_column in predictions.columns:
                    result.prediction_values = predictions[target_column].tolist()
                else:
                    result.prediction_values = predictions.iloc[:, -1].tolist()

                if 'date' in predictions.columns:
                    result.prediction_dates = predictions['date'].dt.strftime('%Y-%m-%d').tolist()
                elif date_column in predictions.columns:
                    result.prediction_dates = predictions[date_column].dt.strftime('%Y-%m-%d').tolist()
                else:
                    # Generate proper future dates
                    result.prediction_dates = self._generate_future_dates(df, date_column, forecast_periods, frequency)

                # Extract confidence intervals if available
                if 'upper_bound' in predictions.columns and 'lower_bound' in predictions.columns:
                    result.confidence_intervals = {
                        'upper': predictions['upper_bound'].tolist(),
                        'lower': predictions['lower_bound'].tolist()
                    }
            else:
                # Handle simple array predictions
                result.prediction_values = predictions.tolist() if hasattr(predictions, 'tolist') else list(predictions)
                # Use the dates from the prediction tuple if available
                if pred_dates:
                    result.prediction_dates = pred_dates
                else:
                    result.prediction_dates = self._generate_future_dates(df, date_column, forecast_periods, frequency)

            # Get model metrics if available
            if hasattr(model_instance, 'get_metrics'):
                result.metrics = model_instance.get_metrics()

            # Calculate basic confidence score based on model type
            result.confidence_score = self._calculate_confidence_score(model_name, result.metrics)

            # Detect patterns
            result.seasonality_detected = self._detect_seasonality(df[target_column])
            result.trend_detected = self._detect_trend(df[target_column])
            result.data_frequency = self._infer_frequency(df, date_column)

            result.status = "completed"
            logger.info(f"Model {model_name} completed successfully")

        except Exception as e:
            result.status = "failed"
            result.error_message = str(e)
            logger.error(f"Model {model_name} failed: {e}")

            # Try fallback to moving average
            try:
                result.fallback_used = True
                result.fallback_reason = f"Primary model failed: {str(e)}"
                # Fix: MovingAverageForecaster expects 'window' not 'window_size'
                fallback_model = MovingAverageForecaster(window=min(7, len(df)//4))

                # Fit with positional args and handle async
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(fallback_model.fit(df, date_column, target_column))
                finally:
                    loop.close()

                # Predict (also async)
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    fallback_predictions_tuple = loop.run_until_complete(fallback_model.predict(forecast_periods))
                    if isinstance(fallback_predictions_tuple, tuple):
                        fallback_predictions, fallback_dates = fallback_predictions_tuple
                    else:
                        fallback_predictions = fallback_predictions_tuple
                        fallback_dates = None
                finally:
                    loop.close()

                if isinstance(fallback_predictions, pd.DataFrame):
                    result.prediction_values = fallback_predictions.iloc[:, -1].tolist()
                else:
                    result.prediction_values = fallback_predictions.tolist() if hasattr(fallback_predictions, 'tolist') else list(fallback_predictions)

                # Use the dates from fallback prediction if available
                if fallback_dates:
                    result.prediction_dates = fallback_dates
                else:
                    result.prediction_dates = self._generate_future_dates(df, date_column, forecast_periods, frequency)
                result.status = "completed"
                result.confidence_score = 0.3  # Lower confidence for fallback
                logger.info(f"Model {model_name} completed with fallback")
            except Exception as fallback_error:
                logger.error(f"Fallback for {model_name} also failed: {fallback_error}")

        finally:
            result.completed_at = datetime.now()
            if result.started_at:
                result.execution_time_ms = int((result.completed_at - result.started_at).total_seconds() * 1000)

        return result

    def _calculate_confidence_score(self, model_name: str, metrics: Dict) -> float:
        """Calculate confidence score based on model type and metrics"""
        base_scores = {
            'sarima': 0.85,
            'prophet': 0.80,
            'lstm': 0.75,
            'xgboost': 0.70,
            'moving_average': 0.50,
            'ensemble': 0.90
        }
        base_score = base_scores.get(model_name, 0.60)

        # Adjust based on metrics if available
        if metrics:
            if 'mape' in metrics:
                mape = metrics['mape']
                if mape < 5:
                    base_score *= 1.1
                elif mape > 20:
                    base_score *= 0.8

        return min(1.0, base_score)

    def _detect_seasonality(self, series: pd.Series) -> bool:
        """Simple seasonality detection"""
        try:
            if len(series) < 24:
                return False
            autocorr = series.autocorr(lag=7)  # Weekly seasonality
            return abs(autocorr) > 0.3
        except:
            return False

    def _detect_trend(self, series: pd.Series) -> str:
        """Simple trend detection"""
        try:
            if len(series) < 3:
                return "none"

            # Calculate simple linear trend
            x = range(len(series))
            correlation = series.corr(pd.Series(x))

            if correlation > 0.3:
                return "increasing"
            elif correlation < -0.3:
                return "decreasing"
            else:
                return "none"
        except:
            return "none"

    def _infer_frequency(self, df: pd.DataFrame, date_column: str) -> str:
        """Infer data frequency from date column"""
        try:
            if date_column and date_column in df.columns:
                dates = pd.to_datetime(df[date_column])
                freq = pd.infer_freq(dates)
                return freq if freq else "D"
            return "D"
        except:
            return "D"

    async def run_models_parallel(self, models: List[str], df: pd.DataFrame,
                                target_column: str, date_column: str,
                                forecast_periods: int,
                                frequency: str = 'daily',
                                model_params: Dict[str, Dict] = None) -> List[ModelResult]:
        """Run multiple models in parallel and return results"""
        if not models:
            models = self.get_available_models()

        if model_params is None:
            model_params = {}

        logger.info(f"Starting parallel execution for {len(models)} models")

        # Create tasks for parallel execution
        tasks = []
        for model_name in models:
            if model_name not in self.model_registry:
                logger.warning(f"Model {model_name} not found in registry, skipping")
                continue

            params = model_params.get(model_name, {})

            # Run in thread pool to avoid blocking
            task = asyncio.get_event_loop().run_in_executor(
                self.thread_pool,
                self._run_single_model,
                model_name, df.copy(), target_column, date_column, forecast_periods, frequency, params
            )
            tasks.append(task)

        # Wait for all models to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out exceptions and log them
        valid_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Model execution failed: {result}")
                # Create failed result
                failed_result = ModelResult(models[i] if i < len(models) else "unknown")
                failed_result.status = "failed"
                failed_result.error_message = str(result)
                valid_results.append(failed_result)
            else:
                valid_results.append(result)

        logger.info(f"Parallel execution completed. {len(valid_results)} results generated")
        return valid_results

    async def store_model_results(self, job_id: str, session_id: str,
                                results: List[ModelResult]) -> bool:
        """Store model results in database"""
        try:
            for result in results:
                await self._store_single_result(job_id, session_id, result)
            logger.info(f"Stored {len(results)} model results for job {job_id}")
            return True
        except Exception as e:
            logger.error(f"Error storing model results: {e}")
            return False

    async def _store_single_result(self, job_id: str, session_id: str,
                                 result: ModelResult):
        """Store a single model result in database"""
        query = """
        INSERT INTO public.prediction_model_results (
            job_id, session_id, model_name, model_version, model_parameters,
            started_at, completed_at, execution_time_ms, status,
            prediction_values, prediction_dates, confidence_intervals,
            metrics, confidence_score, training_data_points, data_frequency,
            seasonality_detected, trend_detected, error_message,
            fallback_used, fallback_reason
        ) VALUES (
            :job_id, :session_id, :model_name, :model_version, :model_parameters,
            :started_at, :completed_at, :execution_time_ms, :status,
            :prediction_values, :prediction_dates, :confidence_intervals,
            :metrics, :confidence_score, :training_data_points, :data_frequency,
            :seasonality_detected, :trend_detected, :error_message,
            :fallback_used, :fallback_reason
        )
        """

        # Convert JSONB fields to JSON strings
        import json
        params = {
            'job_id': job_id,
            'session_id': session_id,
            'model_name': result.model_name,
            'model_version': result.model_version,
            'model_parameters': json.dumps(result.model_parameters),
            'started_at': result.started_at,
            'completed_at': result.completed_at,
            'execution_time_ms': result.execution_time_ms,
            'status': result.status,
            'prediction_values': json.dumps(result.prediction_values),
            'prediction_dates': json.dumps(result.prediction_dates),
            'confidence_intervals': json.dumps(result.confidence_intervals),
            'metrics': json.dumps(result.metrics),
            'confidence_score': result.confidence_score,
            'training_data_points': result.training_data_points,
            'data_frequency': result.data_frequency,
            'seasonality_detected': result.seasonality_detected,
            'trend_detected': result.trend_detected,
            'error_message': result.error_message,
            'fallback_used': result.fallback_used,
            'fallback_reason': result.fallback_reason
        }

        await self.db_manager.execute_query(query, params)

    async def get_model_results(self, job_id: str) -> List[Dict[str, Any]]:
        """Retrieve model results for a job"""
        query = """
        SELECT * FROM public.prediction_model_results_detail
        WHERE job_id = %s
        ORDER BY confidence_score DESC, execution_time_ms ASC
        """

        result_df = await self.db_manager.fetch_data(query, {'job_id': job_id})
        results = result_df.to_dict('records') if not result_df.empty else []
        return [dict(row) for row in results] if results else []

    def _validate_data_for_model(self, df: pd.DataFrame, model_name: str, date_column: str, target_column: str) -> Dict[str, Any]:
        """Validate if data is sufficient for the specific model"""
        try:
            # DEBUG: Log what data we're validating
            logger.warning(f"🔍 VALIDATION DEBUG - Model: {model_name}, Data shape: {df.shape}, Columns: {list(df.columns)}")
            logger.warning(f"🔍 VALIDATION DEBUG - First 3 rows: {df.head(3).to_dict('records') if not df.empty else 'EMPTY'}")

            # Basic data checks
            if df.empty:
                logger.warning(f"❌ VALIDATION FAILED: {model_name} - Dataset is empty")
                return {
                    'is_valid': False,
                    'error_message': 'Dataset is empty',
                    'recommendation': 'Provide data to run predictions'
                }

            if len(df) < 2:
                logger.warning(f"❌ VALIDATION FAILED: {model_name} - Insufficient data: only {len(df)} rows")
                return {
                    'is_valid': False,
                    'error_message': f'Insufficient data: only {len(df)} rows',
                    'recommendation': 'Need at least 2 data points for any forecasting'
                }

            # Check for required columns
            if date_column not in df.columns:
                return {
                    'is_valid': False,
                    'error_message': f'Date column "{date_column}" not found',
                    'recommendation': 'Verify column names in your dataset'
                }

            if target_column not in df.columns:
                return {
                    'is_valid': False,
                    'error_message': f'Target column "{target_column}" not found',
                    'recommendation': 'Verify column names in your dataset'
                }

            # Model-specific validation
            data_points = len(df)

            if model_name.lower() == 'sarima':
                min_required = 24  # Need enough for seasonal patterns
                if data_points < min_required:
                    logger.warning(f"❌ VALIDATION FAILED: {model_name} - Need {min_required} points, got {data_points}")
                    return {
                        'is_valid': False,
                        'error_message': f'SARIMA requires at least {min_required} data points for reliable forecasting. Current: {data_points}',
                        'recommendation': 'Try Moving Average or collect more historical data'
                    }

            elif model_name.lower() == 'prophet':
                min_required = 14  # Prophet needs at least 2 weeks
                if data_points < min_required:
                    return {
                        'is_valid': False,
                        'error_message': f'Prophet requires at least {min_required} data points for reliable forecasting. Current: {data_points}',
                        'recommendation': 'Try Moving Average for datasets with fewer points'
                    }

            elif model_name.lower() == 'lstm':
                min_required = 10  # LSTM needs sequences
                if data_points < min_required:
                    return {
                        'is_valid': False,
                        'error_message': f'LSTM requires at least {min_required} data points for sequence modeling. Current: {data_points}',
                        'recommendation': 'Try Moving Average or XGBoost for small datasets'
                    }

            elif model_name.lower() == 'xgboost':
                min_required = 6  # XGBoost needs lag features
                if data_points < min_required:
                    return {
                        'is_valid': False,
                        'error_message': f'XGBoost requires at least {min_required} data points for lag feature creation. Current: {data_points}',
                        'recommendation': 'Try Moving Average for very small datasets'
                    }

            # Check data quality
            target_data = pd.to_numeric(df[target_column], errors='coerce')
            valid_targets = target_data.dropna()

            if len(valid_targets) < len(df) * 0.8:  # More than 20% invalid values
                return {
                    'is_valid': False,
                    'error_message': f'Too many invalid values in target column: {len(df) - len(valid_targets)} out of {len(df)}',
                    'recommendation': 'Clean your data - ensure target column contains numeric values'
                }

            if valid_targets.std() == 0:  # All values are the same
                return {
                    'is_valid': False,
                    'error_message': 'Target column has no variation (all values are the same)',
                    'recommendation': 'Forecasting requires data with some variation over time'
                }

            return {'is_valid': True, 'message': 'Data validation passed'}

        except Exception as e:
            logger.error(f"Data validation error: {e}")
            return {
                'is_valid': False,
                'error_message': f'Data validation failed: {str(e)}',
                'recommendation': 'Check your data format and column names'
            }

    def cleanup(self):
        """Cleanup resources"""
        if hasattr(self, 'thread_pool'):
            self.thread_pool.shutdown(wait=True)
            logger.info("ModelManager thread pool shut down")