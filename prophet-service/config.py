# Prophet Forecasting Microservice Configuration
import os

# Server configuration
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

# Cache configuration
CACHE_SIZE = int(os.getenv("CACHE_SIZE", "1000"))
CACHE_TTL = int(os.getenv("CACHE_TTL", "300"))

# Logging configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Performance configuration
PROPHET_WORKERS = int(os.getenv("PROPHET_WORKERS", "1"))
MAX_CONCURRENT_FORECASTS = int(os.getenv("MAX_CONCURRENT_FORECASTS", "5"))
