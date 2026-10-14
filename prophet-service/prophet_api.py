#!/usr/bin/env python3
"""
Prophet Forecasting Microservice
Production-ready FastAPI service for time series forecasting using Facebook Prophet
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
from prophet import Prophet
import uuid
from datetime import datetime
import uvicorn
from cachetools import TTLCache
import asyncio
import logging
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Data models
class ProphetRequest(BaseModel):
    data: List[Dict[str, Any]]
    date_column: Optional[str] = None
    target_column: Optional[str] = None
    forecast_periods: int = Field(default=30, ge=1, le=365)
    frequency: str = Field(default="D", pattern="^(D|W|M|Q|Y)$")
    confidence_interval: float = Field(default=0.8, ge=0.1, le=0.99)
    query_id: Optional[str] = None

class ProphetForecastPoint(BaseModel):
    ds: str
    yhat: float
    yhat_lower: float
    yhat_upper: float
    trend: Optional[float] = None
    seasonal: Optional[float] = None
    is_forecast: bool = True

class ProphetPerformanceMetrics(BaseModel):
    mae: float
    rmse: float
    mape: float
    data_points: int
    forecast_points: int

class ProphetForecastResponse(BaseModel):
    forecast_data: List[ProphetForecastPoint]
    performance_metrics: ProphetPerformanceMetrics
    model_info: Dict[str, Any]

class ProphetResultResponse(BaseModel):
    status: str  # fetching, processing, finished, failed, stopped
    response: Optional[ProphetForecastResponse] = None
    error: Optional[str] = None

class ProphetResponse(BaseModel):
    query_id: str

# Create FastAPI app
app = FastAPI(
    title="Prophet Forecasting Microservice",
    description="Time series forecasting using Facebook Prophet",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache for storing results (TTL: 5 minutes)
prophet_results: Dict[str, ProphetResultResponse] = TTLCache(
    maxsize=int(os.getenv("CACHE_SIZE", "1000")), 
    ttl=int(os.getenv("CACHE_TTL", "300"))
)

def detect_columns(df: pd.DataFrame) -> tuple:
    """Auto-detect date and numeric columns"""
    date_column = None
    target_column = None
    
    logger.info(f"Detecting columns in dataframe with shape: {df.shape}")
    logger.info(f"Available columns: {list(df.columns)}")
    
    # Find date column
    for col in df.columns:
        if df[col].dtype == 'object':
            try:
                # Try to parse first few non-null values
                sample_values = df[col].dropna().head(5)
                if len(sample_values) > 0:
                    pd.to_datetime(sample_values)
                    date_column = col
                    logger.info(f"Detected date column: {col}")
                    break
            except:
                continue
    
    # Find numeric column (excluding date column)
    for col in df.columns:
        if col != date_column and pd.api.types.is_numeric_dtype(df[col]):
            target_column = col
            logger.info(f"Detected target column: {col}")
            break
    
    return date_column, target_column

async def run_prophet_forecast(request: ProphetRequest):
    """Run Prophet forecasting in background"""
    query_id = request.query_id
    
    try:
        logger.info(f"Starting Prophet forecast for query_id: {query_id}")
        
        # Set status to processing
        prophet_results[query_id] = ProphetResultResponse(status="processing")
        
        # Convert data to DataFrame
        df = pd.DataFrame(request.data)
        logger.info(f"Loaded dataframe with {len(df)} rows and {len(df.columns)} columns")
        
        # Auto-detect columns if not provided
        if not request.date_column or not request.target_column:
            detected_date, detected_target = detect_columns(df)
            date_col = request.date_column or detected_date
            target_col = request.target_column or detected_target
        else:
            date_col = request.date_column
            target_col = request.target_column
        
        if not date_col or not target_col:
            raise ValueError(f"Could not detect date and target columns. Available columns: {list(df.columns)}")
        
        logger.info(f"Using date_column: {date_col}, target_column: {target_col}")
        
        # Prepare data for Prophet
        prophet_df = pd.DataFrame({
            'ds': pd.to_datetime(df[date_col]),
            'y': pd.to_numeric(df[target_col], errors='coerce')
        })
        
        # Remove any rows with missing values
        initial_rows = len(prophet_df)
        prophet_df = prophet_df.dropna()
        final_rows = len(prophet_df)
        
        if initial_rows != final_rows:
            logger.warning(f"Removed {initial_rows - final_rows} rows with missing values")
        
        if final_rows < 10:
            raise ValueError(f"Need at least 10 data points for forecasting, got {final_rows}")
        
        logger.info(f"Prepared {final_rows} data points for Prophet")
        
        # Create and fit Prophet model
        model = Prophet(
            interval_width=request.confidence_interval,
            daily_seasonality=False,
            weekly_seasonality=True,
            yearly_seasonality=final_rows > 365,
            seasonality_mode='multiplicative' if final_rows > 100 else 'additive'
        )
        
        logger.info("Fitting Prophet model...")
        model.fit(prophet_df)
        logger.info("Prophet model fitted successfully")
        
        # Create future dataframe
        future = model.make_future_dataframe(periods=request.forecast_periods, freq=request.frequency)
        
        # Make predictions
        logger.info(f"Generating forecast for {request.forecast_periods} periods")
        forecast = model.predict(future)
        
        # Calculate performance metrics on historical data
        historical_forecast = forecast[:-request.forecast_periods]
        actual = prophet_df['y'].values
        predicted = historical_forecast['yhat'].values[:len(actual)]
        
        mae = float(np.mean(np.abs(actual - predicted)))
        rmse = float(np.sqrt(np.mean((actual - predicted) ** 2)))
        mape = float(np.mean(np.abs((actual - predicted) / np.where(actual != 0, actual, 1))) * 100)
        
        logger.info(f"Performance metrics - MAE: {mae:.2f}, RMSE: {rmse:.2f}, MAPE: {mape:.2f}%")
        
        # Prepare forecast data
        forecast_data = []
        for i, (_, row) in enumerate(forecast.iterrows()):
            is_forecast = i >= len(prophet_df)
            
            point = ProphetForecastPoint(
                ds=row['ds'].strftime('%Y-%m-%d'),
                yhat=float(row['yhat']),
                yhat_lower=float(row['yhat_lower']),
                yhat_upper=float(row['yhat_upper']),
                trend=float(row.get('trend', 0)),
                seasonal=float(row.get('weekly', 0)) if 'weekly' in row else None,
                is_forecast=is_forecast
            )
            forecast_data.append(point)
        
        # Create response
        response = ProphetForecastResponse(
            forecast_data=forecast_data,
            performance_metrics=ProphetPerformanceMetrics(
                mae=mae,
                rmse=rmse,
                mape=mape,
                data_points=len(prophet_df),
                forecast_points=request.forecast_periods
            ),
            model_info={
                "data_points": len(prophet_df),
                "forecast_periods": request.forecast_periods,
                "frequency": request.frequency,
                "confidence_interval": request.confidence_interval,
                "date_column": date_col,
                "target_column": target_col,
                "model_components": ["trend", "weekly"] + (["yearly"] if final_rows > 365 else [])
            }
        )
        
        # Store successful result
        prophet_results[query_id] = ProphetResultResponse(
            status="finished",
            response=response
        )
        
        logger.info(f"Prophet forecast completed successfully for query_id: {query_id}")
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Prophet forecast failed for query_id: {query_id}, error: {error_msg}")
        
        # Store error result
        prophet_results[query_id] = ProphetResultResponse(
            status="failed",
            error=error_msg
        )

@app.post("/v1/prophet", response_model=ProphetResponse)
async def create_prophet_forecast(request: ProphetRequest, background_tasks: BackgroundTasks):
    """Start Prophet forecasting"""
    query_id = str(uuid.uuid4())
    request.query_id = query_id
    
    logger.info(f"Received Prophet forecast request with query_id: {query_id}")
    logger.info(f"Request parameters - data_points: {len(request.data)}, forecast_periods: {request.forecast_periods}")
    
    # Initialize with fetching status
    prophet_results[query_id] = ProphetResultResponse(status="fetching")
    
    # Start background task
    background_tasks.add_task(run_prophet_forecast, request)
    
    return ProphetResponse(query_id=query_id)

@app.get("/v1/prophet/{query_id}/result", response_model=ProphetResultResponse)
async def get_prophet_result(query_id: str):
    """Get Prophet forecasting result"""
    if query_id not in prophet_results:
        raise HTTPException(status_code=404, detail="Query ID not found")
    
    result = prophet_results[query_id]
    logger.debug(f"Retrieved result for query_id: {query_id}, status: {result.status}")
    
    return result

@app.patch("/v1/prophet/{query_id}")
async def stop_prophet_forecast(query_id: str):
    """Stop Prophet forecasting"""
    if query_id not in prophet_results:
        raise HTTPException(status_code=404, detail="Query ID not found")
    
    prophet_results[query_id] = ProphetResultResponse(status="stopped")
    logger.info(f"Stopped Prophet forecast for query_id: {query_id}")
    
    return {"message": "Forecast stopped"}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "prophet-forecasting-microservice",
        "version": "1.0.0",
        "active_forecasts": len([r for r in prophet_results.values() if r.status in ["fetching", "processing"]]),
        "cached_results": len(prophet_results)
    }

@app.get("/metrics")
async def get_metrics():
    """Service metrics endpoint"""
    statuses = {}
    for result in prophet_results.values():
        status = result.status
        statuses[status] = statuses.get(status, 0) + 1
    
    return {
        "cache_size": len(prophet_results),
        "status_counts": statuses,
        "cache_max_size": prophet_results.maxsize,
        "cache_ttl": prophet_results.ttl
    }

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    
    logger.info(f"Starting Prophet Forecasting Microservice on {host}:{port}")
    logger.info("🚀 Prophet forecasting available")
    logger.info(f"📖 API docs at http://{host}:{port}/docs")
    logger.info("🔧 Production-ready microservice with health checks and metrics")
    
    uvicorn.run(
        app, 
        host=host, 
        port=port,
        log_level="info",
        access_log=True
    )
