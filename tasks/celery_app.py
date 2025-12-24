"""
AutoFlow Bot - Celery Application
Task queue configuration for background jobs
"""

from celery import Celery
from celery.schedules import crontab

from config.settings import settings


# Create Celery app
celery_app = Celery(
    "autoflow",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["tasks.scheduled_tasks"],
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    
    # Task execution
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    
    # Results
    result_expires=3600,  # 1 hour
    
    # Retry settings
    task_default_retry_delay=60,
    task_max_retries=3,
    
    # Beat schedule (periodic tasks)
    beat_schedule={
        # Check monitors every minute
        "check-monitors-every-minute": {
            "task": "tasks.scheduled_tasks.check_due_monitors",
            "schedule": 60.0,  # seconds
        },
        # Cleanup old data daily
        "cleanup-old-data-daily": {
            "task": "tasks.scheduled_tasks.cleanup_old_data",
            "schedule": crontab(hour=3, minute=0),  # 3 AM UTC
        },
        # Generate daily reports
        "generate-daily-reports": {
            "task": "tasks.scheduled_tasks.generate_daily_reports",
            "schedule": crontab(hour=8, minute=0),  # 8 AM UTC
        },
        # Health check every 5 minutes
        "system-health-check": {
            "task": "tasks.scheduled_tasks.system_health_check",
            "schedule": 300.0,  # 5 minutes
        },
        # Update system stats hourly
        "update-system-stats": {
            "task": "tasks.scheduled_tasks.update_system_stats",
            "schedule": crontab(minute=0),  # Every hour
        },
    },
    
    # Task routes
    task_routes={
        "tasks.scheduled_tasks.check_monitor": {"queue": "monitors"},
        "tasks.scheduled_tasks.send_notification": {"queue": "notifications"},
        "tasks.scheduled_tasks.*": {"queue": "default"},
    },
    
    # Concurrency
    worker_concurrency=4,
)


# Optional: Sentry integration for error tracking
if settings.sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[CeleryIntegration()],
        traces_sample_rate=0.1,
    )


# Task base class with logging
class LoggedTask(celery_app.Task):
    """Base task class with logging."""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Handle task failure."""
        from utils.logger import logger
        logger.error(
            f"Task {self.name}[{task_id}] failed: {exc}",
            extra={"args": args, "kwargs": kwargs},
        )
        super().on_failure(exc, task_id, args, kwargs, einfo)
    
    def on_success(self, retval, task_id, args, kwargs):
        """Handle task success."""
        from utils.logger import logger
        logger.debug(f"Task {self.name}[{task_id}] completed successfully")
        super().on_success(retval, task_id, args, kwargs)
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Handle task retry."""
        from utils.logger import logger
        logger.warning(f"Task {self.name}[{task_id}] retrying: {exc}")
        super().on_retry(exc, task_id, args, kwargs, einfo)


# Set base task class
celery_app.Task = LoggedTask
