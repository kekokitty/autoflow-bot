"""
AutoFlow Bot - API Schemas
Pydantic models for request/response validation
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ConfigDict

from database.models import MonitorType, MonitorStatus


# User schemas

class UserBase(BaseModel):
    """Base user schema."""
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None


class UserResponse(UserBase):
    """User response schema."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    telegram_id: Optional[int] = None
    role: str
    notifications_enabled: bool
    created_at: datetime
    last_active_at: Optional[datetime] = None


# Monitor schemas

class MonitorBase(BaseModel):
    """Base monitor schema."""
    name: str = Field(..., min_length=1, max_length=100)
    type: MonitorType
    url: Optional[str] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    check_interval: int = Field(default=60, ge=5, le=1440)


class MonitorCreate(MonitorBase):
    """Monitor creation schema."""
    pass


class MonitorUpdate(BaseModel):
    """Monitor update schema."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    url: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    check_interval: Optional[int] = Field(None, ge=5, le=1440)
    status: Optional[MonitorStatus] = None


class MonitorResponse(MonitorBase):
    """Monitor response schema."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    user_id: int
    status: MonitorStatus
    last_check: Optional[datetime] = None
    last_value: Optional[str] = None
    error_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime] = None


# Data point schemas

class DataPointResponse(BaseModel):
    """Data point response schema."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    monitor_id: int
    value: str
    numeric_value: Optional[float] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# Notification schemas

class NotificationResponse(BaseModel):
    """Notification response schema."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    user_id: int
    monitor_id: Optional[int] = None
    channel: str
    message: str
    status: str
    created_at: datetime


# Statistics schemas

class StatsResponse(BaseModel):
    """User statistics response schema."""
    total_monitors: int
    active_monitors: int
    monitors_by_type: Dict[str, int]
    total_notifications: int
    recent_alerts: int


# Pagination

class PaginatedResponse(BaseModel):
    """Generic paginated response."""
    items: List[Any]
    total: int
    page: int
    per_page: int
    pages: int


# Job schemas

class JobPostingResponse(BaseModel):
    """Job posting response schema."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    monitor_id: int
    title: str
    company: Optional[str] = None
    location: Optional[str] = None
    salary: Optional[str] = None
    url: str
    posted_date: Optional[datetime] = None
    created_at: datetime


# News schemas

class NewsArticleResponse(BaseModel):
    """News article response schema."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    monitor_id: int
    title: str
    source: Optional[str] = None
    url: str
    summary: Optional[str] = None
    sentiment_score: Optional[float] = None
    published_at: Optional[datetime] = None
    created_at: datetime


# API key schemas

class APIKeyCreate(BaseModel):
    """API key creation schema."""
    name: str = Field(..., min_length=1, max_length=100)
    expires_in_days: Optional[int] = Field(None, ge=1, le=365)


class APIKeyResponse(BaseModel):
    """API key response schema."""
    id: int
    name: str
    key: str  # Only returned on creation
    created_at: datetime
    expires_at: Optional[datetime] = None


# Webhook schemas

class WebhookPayload(BaseModel):
    """Incoming webhook payload schema."""
    event: str
    data: Dict[str, Any]
    timestamp: Optional[datetime] = None


class WebhookResponse(BaseModel):
    """Webhook response schema."""
    success: bool
    message: str
