"""
AutoFlow Bot - Logging Configuration
Structured logging with Loguru
"""

import sys
from pathlib import Path
from typing import Any, Dict

from loguru import logger

from config.settings import settings


def setup_logging() -> None:
    """Configure application logging."""
    
    # Remove default handler
    logger.remove()
    
    # Log format
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )
    
    # Console handler
    logger.add(
        sys.stderr,
        format=log_format,
        level=settings.log_level,
        colorize=True,
        backtrace=True,
        diagnose=settings.is_development,
    )
    
    # Create logs directory
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # File handler for all logs
    logger.add(
        logs_dir / "autoflow_{time:YYYY-MM-DD}.log",
        format=log_format,
        level="DEBUG",
        rotation="00:00",  # Rotate at midnight
        retention="30 days",
        compression="gz",
        backtrace=True,
        diagnose=True,
    )
    
    # File handler for errors only
    logger.add(
        logs_dir / "errors_{time:YYYY-MM-DD}.log",
        format=log_format,
        level="ERROR",
        rotation="00:00",
        retention="90 days",
        compression="gz",
        backtrace=True,
        diagnose=True,
    )
    
    # JSON handler for structured logging (useful for log aggregation)
    if settings.is_production:
        logger.add(
            logs_dir / "autoflow_{time:YYYY-MM-DD}.json",
            format="{message}",
            level="INFO",
            rotation="00:00",
            retention="30 days",
            compression="gz",
            serialize=True,
        )
    
    logger.info(f"Logging configured - Level: {settings.log_level}")


def get_logger(name: str) -> "logger":
    """Get a logger instance with context."""
    return logger.bind(module=name)


class LoggerContext:
    """Context manager for adding context to logs."""
    
    def __init__(self, **context: Any) -> None:
        self.context = context
        self._token = None
    
    def __enter__(self) -> "logger":
        self._token = logger.contextualize(**self.context)
        return logger
    
    def __exit__(self, *args: Any) -> None:
        if self._token:
            self._token.__exit__(*args)


def log_execution_time(func_name: str, execution_time: float) -> None:
    """Log function execution time."""
    logger.debug(f"{func_name} executed in {execution_time:.3f}s")


def log_request(
    method: str,
    url: str,
    status_code: int,
    duration: float,
    extra: Dict[str, Any] = None,
) -> None:
    """Log HTTP request."""
    msg = f"{method} {url} - {status_code} ({duration:.3f}s)"
    if extra:
        msg += f" - {extra}"
    
    if status_code >= 500:
        logger.error(msg)
    elif status_code >= 400:
        logger.warning(msg)
    else:
        logger.info(msg)


def log_db_query(query: str, duration: float, rows_affected: int = 0) -> None:
    """Log database query."""
    # Truncate long queries
    short_query = query[:200] + "..." if len(query) > 200 else query
    logger.debug(f"DB Query ({duration:.3f}s, {rows_affected} rows): {short_query}")


def log_task_execution(
    task_name: str,
    status: str,
    duration: float = None,
    error: str = None,
) -> None:
    """Log Celery task execution."""
    msg = f"Task {task_name}: {status}"
    if duration:
        msg += f" ({duration:.3f}s)"
    if error:
        msg += f" - Error: {error}"
        logger.error(msg)
    else:
        logger.info(msg)


def log_scrape_result(
    url: str,
    success: bool,
    duration: float,
    data_points: int = 0,
    error: str = None,
) -> None:
    """Log scraping result."""
    if success:
        logger.info(f"Scraped {url} - {data_points} points ({duration:.3f}s)")
    else:
        logger.error(f"Scrape failed {url} - {error} ({duration:.3f}s)")


def log_notification(
    channel: str,
    recipient: str,
    success: bool,
    error: str = None,
) -> None:
    """Log notification send attempt."""
    if success:
        logger.info(f"Notification sent via {channel} to {recipient}")
    else:
        logger.error(f"Notification failed via {channel} to {recipient}: {error}")


# Initialize logging on import
setup_logging()
