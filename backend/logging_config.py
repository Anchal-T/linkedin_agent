"""
Logging configuration for LinkedIn Agent
"""
import logging
import logging.config
import sys
from pathlib import Path
from typing import Dict, Any

from .config import config

def setup_logging() -> None:
    """Setup application logging"""
    
    # Create logs directory
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # Logging configuration
    logging_config: Dict[str, Any] = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "format": config.log_format,
                "datefmt": "%Y-%m-%d %H:%M:%S"
            },
            "detailed": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S"
            },
            "json": {
                "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
                "format": "%(asctime)s %(name)s %(levelname)s %(funcName)s %(lineno)d %(message)s"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": config.log_level,
                "formatter": "standard",
                "stream": sys.stdout
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": config.log_level,
                "formatter": "detailed",
                "filename": "logs/app.log",
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5
            },
            "error_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "ERROR",
                "formatter": "detailed",
                "filename": "logs/error.log",
                "maxBytes": 10485760,  # 10MB
                "backupCount": 5
            }
        },
        "loggers": {
            "": {  # Root logger
                "level": config.log_level,
                "handlers": ["console", "file", "error_file"]
            },
            "sqlalchemy.engine": {
                "level": "WARNING",  # Reduce SQL query noise
                "handlers": ["file"],
                "propagate": False
            },
            "requests": {
                "level": "WARNING",
                "handlers": ["file"],
                "propagate": False
            },
            "urllib3": {
                "level": "WARNING",
                "handlers": ["file"],
                "propagate": False
            }
        }
    }
    
    # Use JSON formatter in production
    if config.environment == "production":
        logging_config["handlers"]["console"]["formatter"] = "json"
        logging_config["handlers"]["file"]["formatter"] = "json"
    
    # Configure logging
    logging.config.dictConfig(logging_config)
    
    # Log startup info
    logger = logging.getLogger(__name__)
    logger.info(f"Logging configured for environment: {config.environment}")
    logger.info(f"Log level: {config.log_level}")

def get_logger(name: str) -> logging.Logger:
    """Get logger for module"""
    return logging.getLogger(name)

# Request logging middleware
def log_request_info(request, response_status: int, response_time: float):
    """Log request information"""
    logger = get_logger("request")
    
    log_data = {
        "method": request.method,
        "url": request.url,
        "remote_addr": request.remote_addr,
        "user_agent": request.headers.get("User-Agent", ""),
        "status_code": response_status,
        "response_time_ms": round(response_time * 1000, 2)
    }
    
    # Add user info if available
    user_id = request.headers.get("x-user-id")
    if user_id:
        log_data["user_id"] = user_id
    
    # Log level based on status code
    if response_status >= 500:
        logger.error("Request completed", extra=log_data)
    elif response_status >= 400:
        logger.warning("Request completed", extra=log_data)
    else:
        logger.info("Request completed", extra=log_data)

def log_error(error: Exception, context: Dict[str, Any] = None):
    """Log error with context"""
    logger = get_logger("error")
    
    log_data = {
        "error_type": type(error).__name__,
        "error_message": str(error),
    }
    
    if context:
        log_data.update(context)
    
    logger.error("Application error", extra=log_data, exc_info=True)
