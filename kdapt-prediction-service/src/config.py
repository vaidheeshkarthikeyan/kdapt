from pydantic_settings import BaseSettings
from typing import Optional, List
import os


class Settings(BaseSettings):
    """Application settings"""
    
    # Service configuration
    service_name: str = "kdapt-prediction-service"
    version: str = "1.0.0"
    debug: bool = False
    
    # gRPC server settings
    grpc_host: str = "0.0.0.0"
    grpc_port: int = 50051
    
    # FastAPI settings (for HTTP endpoints if needed)
    fastapi_host: str = "0.0.0.0"
    fastapi_port: int = 8000
    
    # Database settings
    database_url: Optional[str] = None
    database_type: str = "postgresql"

    # Wren-AI database for reading questions data
    wren_database_url: Optional[str] = None

    @property
    def effective_wren_database_url(self) -> Optional[str]:
        """Get Wren database URL from environment variables"""
        import os
        return os.getenv('WREN_DATABASE_URL', self.wren_database_url)
    
    # ML Model settings
    default_models: List[str] = ["SARIMA", "LSTM", "MovingAverage", "Prophet", "XGBoost"]
    ensemble_enabled: bool = True
    max_forecast_periods: int = 12
    default_frequency: str = "MS"  # Month Start
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "{time} | {level} | {module} | {message}"
    
    # Performance settings
    max_workers: int = 4
    request_timeout: int = 300  # 5 minutes
    max_concurrent_requests: int = 10
    
    # Cache settings
    cache_enabled: bool = True
    cache_ttl: int = 3600  # 1 hour
    
    class Config:
        env_file = ".env"
        env_prefix = "PREDICTION_"


# Global settings instance
settings = Settings()