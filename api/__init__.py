"""
AutoFlow Bot - API Module
FastAPI application and routes
"""

from api.main import app
from api.routes import router
from api.schemas import (
    UserResponse,
    MonitorCreate,
    MonitorUpdate,
    MonitorResponse,
    DataPointResponse,
    NotificationResponse,
    StatsResponse,
)
from api.dependencies import (
    get_db,
    get_current_user,
    require_admin,
    rate_limit,
)


__all__ = [
    "app",
    "router",
    "UserResponse",
    "MonitorCreate",
    "MonitorUpdate",
    "MonitorResponse",
    "DataPointResponse",
    "NotificationResponse",
    "StatsResponse",
    "get_db",
    "get_current_user",
    "require_admin",
    "rate_limit",
]
