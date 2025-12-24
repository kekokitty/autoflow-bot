"""
AutoFlow Bot - Database Models
SQLAlchemy ORM models for the application
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(AsyncAttrs, DeclarativeBase):
    """Base class for all models."""
    pass


# ============================================
# Enums
# ============================================

class MonitorType(str, Enum):
    """Types of monitors."""
    PRICE = "price"
    JOB = "job"
    NEWS = "news"
    STOCK = "stock"
    CRYPTO = "crypto"
    WEBSITE = "website"


class MonitorStatus(str, Enum):
    """Monitor status."""
    ACTIVE = "active"
    PAUSED = "paused"
    ERROR = "error"
    DISABLED = "disabled"


class NotificationChannel(str, Enum):
    """Notification channels."""
    TELEGRAM = "telegram"
    DISCORD = "discord"
    EMAIL = "email"


class NotificationPriority(str, Enum):
    """Notification priority levels."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class UserRole(str, Enum):
    """User roles."""
    USER = "user"
    PREMIUM = "premium"
    ADMIN = "admin"


# ============================================
# User Model
# ============================================

class User(Base):
    """User model for storing user information."""
    
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default=UserRole.USER.value)
    
    # Subscription settings
    is_subscribed: Mapped[bool] = mapped_column(Boolean, default=True)
    notification_channels: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    
    # API access
    api_key: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    api_key_created_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Limits
    monitor_limit: Mapped[int] = mapped_column(Integer, default=5)
    notification_limit: Mapped[int] = mapped_column(Integer, default=100)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    last_active_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    monitors: Mapped[List["Monitor"]] = relationship(
        "Monitor", back_populates="user", cascade="all, delete-orphan"
    )
    notifications: Mapped[List["NotificationLog"]] = relationship(
        "NotificationLog", back_populates="user", cascade="all, delete-orphan"
    )
    
    def __repr__(self) -> str:
        return f"<User(id={self.id}, telegram_id={self.telegram_id}, username={self.username})>"
    
    @property
    def is_admin(self) -> bool:
        """Check if user is admin."""
        return self.role == UserRole.ADMIN.value
    
    @property
    def is_premium(self) -> bool:
        """Check if user is premium or admin."""
        return self.role in [UserRole.PREMIUM.value, UserRole.ADMIN.value]
    
    @property
    def display_name(self) -> str:
        """Get user display name."""
        if self.first_name:
            return f"{self.first_name} {self.last_name or ''}".strip()
        return self.username or f"User {self.telegram_id}"


# ============================================
# Monitor Model
# ============================================

class Monitor(Base):
    """Monitor model for tracking various sources."""
    
    __tablename__ = "monitors"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Monitor configuration
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Type-specific configuration (stored as JSON)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    # Example config for different types:
    # Price: {"threshold": 10, "check_interval": 30, "selector": ".price"}
    # Job: {"keywords": ["python", "remote"], "location": "remote"}
    # News: {"keywords": ["tech", "AI"], "sources": ["hackernews"]}
    
    # Status
    status: Mapped[str] = mapped_column(String(50), default=MonitorStatus.ACTIVE.value)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Scheduling
    check_interval: Mapped[int] = mapped_column(Integer, default=30)  # minutes
    next_check_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="monitors")
    data_points: Mapped[List["DataPoint"]] = relationship(
        "DataPoint", back_populates="monitor", cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("ix_monitors_status_next_check", "status", "next_check_at"),
        Index("ix_monitors_user_type", "user_id", "type"),
    )
    
    def __repr__(self) -> str:
        return f"<Monitor(id={self.id}, name={self.name}, type={self.type})>"
    
    @property
    def is_active(self) -> bool:
        """Check if monitor is active."""
        return self.status == MonitorStatus.ACTIVE.value
    
    @property
    def needs_check(self) -> bool:
        """Check if monitor needs to be checked."""
        if not self.is_active:
            return False
        if self.next_check_at is None:
            return True
        from utils.helpers import utc_now
        return utc_now() >= self.next_check_at


# ============================================
# DataPoint Model
# ============================================

class DataPoint(Base):
    """DataPoint model for storing historical data."""
    
    __tablename__ = "data_points"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    monitor_id: Mapped[int] = mapped_column(Integer, ForeignKey("monitors.id"), nullable=False)
    
    # Data
    value: Mapped[str] = mapped_column(Text, nullable=False)
    numeric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    
    # Relationships
    monitor: Mapped["Monitor"] = relationship("Monitor", back_populates="data_points")
    
    __table_args__ = (
        Index("ix_data_points_monitor_created", "monitor_id", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<DataPoint(id={self.id}, monitor_id={self.monitor_id}, value={self.value})>"


# ============================================
# NotificationLog Model
# ============================================

class NotificationLog(Base):
    """NotificationLog model for tracking sent notifications."""
    
    __tablename__ = "notification_logs"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    monitor_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("monitors.id"), nullable=True)
    
    # Notification details
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    priority: Mapped[str] = mapped_column(String(50), default=NotificationPriority.NORMAL.value)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    
    # Status
    sent: Mapped[bool] = mapped_column(Boolean, default=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    
    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="notifications")
    
    __table_args__ = (
        Index("ix_notification_logs_user_created", "user_id", "created_at"),
        Index("ix_notification_logs_sent", "sent", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<NotificationLog(id={self.id}, channel={self.channel}, sent={self.sent})>"


# ============================================
# JobPosting Model (for job monitor)
# ============================================

class JobPosting(Base):
    """JobPosting model for storing job listings."""
    
    __tablename__ = "job_postings"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    monitor_id: Mapped[int] = mapped_column(Integer, ForeignKey("monitors.id"), nullable=False)
    
    # Job details
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    salary: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    
    # Status
    is_notified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Timestamps
    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    
    __table_args__ = (
        UniqueConstraint("monitor_id", "external_id", name="uq_job_monitor_external"),
        Index("ix_job_postings_monitor_notified", "monitor_id", "is_notified"),
    )
    
    def __repr__(self) -> str:
        return f"<JobPosting(id={self.id}, title={self.title}, company={self.company})>"


# ============================================
# NewsArticle Model (for news monitor)
# ============================================

class NewsArticle(Base):
    """NewsArticle model for storing news articles."""
    
    __tablename__ = "news_articles"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    monitor_id: Mapped[int] = mapped_column(Integer, ForeignKey("monitors.id"), nullable=False)
    
    # Article details
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    author: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    
    # Analysis
    sentiment_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    keywords: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    
    # Status
    is_notified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Timestamps
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    
    __table_args__ = (
        UniqueConstraint("monitor_id", "external_id", name="uq_news_monitor_external"),
        Index("ix_news_articles_monitor_notified", "monitor_id", "is_notified"),
    )
    
    def __repr__(self) -> str:
        return f"<NewsArticle(id={self.id}, title={self.title}, source={self.source})>"


# ============================================
# SystemStats Model
# ============================================

class SystemStats(Base):
    """SystemStats model for storing system statistics."""
    
    __tablename__ = "system_stats"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # Stats
    stat_type: Mapped[str] = mapped_column(String(100), nullable=False)
    stat_value: Mapped[float] = mapped_column(Float, nullable=False)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    
    __table_args__ = (
        Index("ix_system_stats_type_created", "stat_type", "created_at"),
    )
    
    def __repr__(self) -> str:
        return f"<SystemStats(id={self.id}, type={self.stat_type}, value={self.stat_value})>"
