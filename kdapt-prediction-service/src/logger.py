import sys
from loguru import logger
from .config import settings


def setup_logger():
    """Configure loguru logger with custom format and level"""
    
    # Remove default handler
    logger.remove()
    
    # Add custom handler
    logger.add(
        sys.stdout,
        format=settings.log_format,
        level=settings.log_level,
        colorize=True,
        backtrace=True,
        diagnose=True
    )
    
    # Add file handler for production
    if not settings.debug:
        logger.add(
            "logs/prediction-service.log",
            format=settings.log_format,
            level=settings.log_level,
            rotation="100 MB",
            retention="30 days",
            compression="gz"
        )
    
    return logger


# Initialize logger
setup_logger()