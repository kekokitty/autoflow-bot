"""
AutoFlow Bot - Database Module
"""

from database.crud import (
    data_point_crud,
    job_crud,
    monitor_crud,
    news_crud,
    notification_crud,
    stats_crud,
    user_crud,
)
from database.models import (
    Base,
    DataPoint,
    JobPosting,
    Monitor,
    MonitorStatus,
    MonitorType,
    NewsArticle,
    NotificationChannel,
    NotificationLog,
    NotificationPriority,
    SystemStats,
    User,
    UserRole,
)
from database.session import (
    async_session_factory,
    create_tables,
    db_manager,
    drop_tables,
    engine,
    get_db,
    get_session,
)

__all__ = [
    # Session
    "engine",
    "async_session_factory",
    "get_session",
    "get_db",
    "create_tables",
    "drop_tables",
    "db_manager",
    # Models
    "Base",
    "User",
    "UserRole",
    "Monitor",
    "MonitorType",
    "MonitorStatus",
    "DataPoint",
    "NotificationLog",
    "NotificationChannel",
    "NotificationPriority",
    "JobPosting",
    "NewsArticle",
    "SystemStats",
    # CRUD
    "user_crud",
    "monitor_crud",
    "data_point_crud",
    "notification_crud",
    "job_crud",
    "news_crud",
    "stats_crud",
]
