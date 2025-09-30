import logging
import sys
from typing import Any, Dict
import structlog
from datetime import datetime
import json


def setup_logging():
    """Setup structured logging with structlog"""
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """Get a structured logger instance"""
    return structlog.get_logger(name)


class LoggerMixin:
    """Mixin class to add logging capabilities to any class"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logger = get_logger(f"{self.__class__.__module__}.{self.__class__.__name__}")
    
    def log_operation(self, operation: str, **kwargs):
        """Log an operation with context"""
        self.logger.info(
            "operation_executed",
            operation=operation,
            class_name=self.__class__.__name__,
            **kwargs
        )
    
    def log_error(self, error: Exception, operation: str = None, **kwargs):
        """Log an error with context"""
        self.logger.error(
            "operation_failed",
            error=str(error),
            error_type=type(error).__name__,
            operation=operation,
            class_name=self.__class__.__name__,
            **kwargs
        )
    
    def log_performance(self, operation: str, duration: float, **kwargs):
        """Log performance metrics"""
        self.logger.info(
            "performance_metric",
            operation=operation,
            duration_seconds=duration,
            class_name=self.__class__.__name__,
            **kwargs
        )