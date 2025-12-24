"""
AutoFlow Bot - CRUD Operations
Database operations for all models
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Type, TypeVar

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.models import (
    Base,
    DataPoint,
    JobPosting,
    Monitor,
    MonitorStatus,
    MonitorType,
    NewsArticle,
    NotificationLog,
    SystemStats,
    User,
    UserRole,
)
from utils.helpers import generate_api_key, utc_now

ModelType = TypeVar("ModelType", bound=Base)


# ============================================
# Base CRUD Operations
# ============================================

class CRUDBase:
    """Base class for CRUD operations."""
    
    def __init__(self, model: Type[ModelType]):
        self.model = model
    
    async def get(self, db: AsyncSession, id: int) -> Optional[ModelType]:
        """Get single record by ID."""
        result = await db.execute(select(self.model).where(self.model.id == id))
        return result.scalar_one_or_none()
    
    async def get_multi(
        self,
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 100,
    ) -> Sequence[ModelType]:
        """Get multiple records with pagination."""
        result = await db.execute(
            select(self.model).offset(skip).limit(limit)
        )
        return result.scalars().all()
    
    async def create(self, db: AsyncSession, **kwargs: Any) -> ModelType:
        """Create new record."""
        obj = self.model(**kwargs)
        db.add(obj)
        await db.flush()
        await db.refresh(obj)
        return obj
    
    async def update(
        self,
        db: AsyncSession,
        id: int,
        **kwargs: Any,
    ) -> Optional[ModelType]:
        """Update record by ID."""
        await db.execute(
            update(self.model).where(self.model.id == id).values(**kwargs)
        )
        return await self.get(db, id)
    
    async def delete(self, db: AsyncSession, id: int) -> bool:
        """Delete record by ID."""
        result = await db.execute(
            delete(self.model).where(self.model.id == id)
        )
        return result.rowcount > 0
    
    async def count(self, db: AsyncSession) -> int:
        """Count all records."""
        result = await db.execute(select(func.count(self.model.id)))
        return result.scalar() or 0


# ============================================
# User CRUD
# ============================================

class CRUDUser(CRUDBase):
    """CRUD operations for User model."""
    
    def __init__(self):
        super().__init__(User)
    
    async def get_by_telegram_id(
        self,
        db: AsyncSession,
        telegram_id: int,
    ) -> Optional[User]:
        """Get user by Telegram ID."""
        result = await db.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_api_key(
        self,
        db: AsyncSession,
        api_key: str,
    ) -> Optional[User]:
        """Get user by API key."""
        result = await db.execute(
            select(User).where(User.api_key == api_key)
        )
        return result.scalar_one_or_none()
    
    async def create_or_update(
        self,
        db: AsyncSession,
        telegram_id: int,
        **kwargs: Any,
    ) -> User:
        """Create new user or update existing."""
        user = await self.get_by_telegram_id(db, telegram_id)
        
        if user:
            # Update existing user
            for key, value in kwargs.items():
                if hasattr(user, key):
                    setattr(user, key, value)
            user.last_active_at = utc_now()
            await db.flush()
            await db.refresh(user)
        else:
            # Create new user
            user = await self.create(
                db,
                telegram_id=telegram_id,
                last_active_at=utc_now(),
                **kwargs,
            )
        
        return user
    
    async def get_admins(self, db: AsyncSession) -> Sequence[User]:
        """Get all admin users."""
        result = await db.execute(
            select(User).where(User.role == UserRole.ADMIN.value)
        )
        return result.scalars().all()
    
    async def get_subscribed_users(self, db: AsyncSession) -> Sequence[User]:
        """Get all subscribed users."""
        result = await db.execute(
            select(User).where(User.is_subscribed == True)
        )
        return result.scalars().all()
    
    async def generate_api_key_for_user(
        self,
        db: AsyncSession,
        user_id: int,
    ) -> Optional[str]:
        """Generate new API key for user."""
        api_key = generate_api_key()
        await self.update(
            db,
            user_id,
            api_key=api_key,
            api_key_created_at=utc_now(),
        )
        return api_key
    
    async def update_last_active(
        self,
        db: AsyncSession,
        telegram_id: int,
    ) -> None:
        """Update user's last active timestamp."""
        await db.execute(
            update(User)
            .where(User.telegram_id == telegram_id)
            .values(last_active_at=utc_now())
        )
    
    async def get_active_users_count(
        self,
        db: AsyncSession,
        days: int = 7,
    ) -> int:
        """Count users active in the last N days."""
        threshold = utc_now() - timedelta(days=days)
        result = await db.execute(
            select(func.count(User.id)).where(User.last_active_at >= threshold)
        )
        return result.scalar() or 0


# ============================================
# Monitor CRUD
# ============================================

class CRUDMonitor(CRUDBase):
    """CRUD operations for Monitor model."""
    
    def __init__(self):
        super().__init__(Monitor)
    
    async def get_with_user(
        self,
        db: AsyncSession,
        monitor_id: int,
    ) -> Optional[Monitor]:
        """Get monitor with user relationship loaded."""
        result = await db.execute(
            select(Monitor)
            .options(selectinload(Monitor.user))
            .where(Monitor.id == monitor_id)
        )
        return result.scalar_one_or_none()
    
    async def get_user_monitors(
        self,
        db: AsyncSession,
        user_id: int,
        monitor_type: Optional[str] = None,
    ) -> Sequence[Monitor]:
        """Get all monitors for a user."""
        query = select(Monitor).where(Monitor.user_id == user_id)
        
        if monitor_type:
            query = query.where(Monitor.type == monitor_type)
        
        result = await db.execute(query.order_by(Monitor.created_at.desc()))
        return result.scalars().all()
    
    async def get_active_monitors(
        self,
        db: AsyncSession,
        monitor_type: Optional[str] = None,
    ) -> Sequence[Monitor]:
        """Get all active monitors."""
        query = select(Monitor).where(Monitor.status == MonitorStatus.ACTIVE.value)
        
        if monitor_type:
            query = query.where(Monitor.type == monitor_type)
        
        result = await db.execute(
            query.options(selectinload(Monitor.user))
        )
        return result.scalars().all()
    
    async def get_due_monitors(
        self,
        db: AsyncSession,
        limit: int = 100,
    ) -> Sequence[Monitor]:
        """Get monitors that are due for checking."""
        now = utc_now()
        result = await db.execute(
            select(Monitor)
            .options(selectinload(Monitor.user))
            .where(
                and_(
                    Monitor.status == MonitorStatus.ACTIVE.value,
                    or_(
                        Monitor.next_check_at.is_(None),
                        Monitor.next_check_at <= now,
                    ),
                )
            )
            .order_by(Monitor.next_check_at.nulls_first())
            .limit(limit)
        )
        return result.scalars().all()
    
    async def update_check_status(
        self,
        db: AsyncSession,
        monitor_id: int,
        last_value: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        """Update monitor after check."""
        now = utc_now()
        
        # Get monitor to calculate next check
        monitor = await self.get(db, monitor_id)
        if not monitor:
            return
        
        next_check = now + timedelta(minutes=monitor.check_interval)
        
        update_data = {
            "last_checked_at": now,
            "next_check_at": next_check,
        }
        
        if error:
            update_data["last_error"] = error
            update_data["error_count"] = Monitor.error_count + 1
            # Disable after too many errors
            if monitor.error_count >= 5:
                update_data["status"] = MonitorStatus.ERROR.value
        else:
            update_data["last_value"] = last_value
            update_data["last_error"] = None
            update_data["error_count"] = 0
        
        await db.execute(
            update(Monitor).where(Monitor.id == monitor_id).values(**update_data)
        )
    
    async def pause_monitor(self, db: AsyncSession, monitor_id: int) -> None:
        """Pause a monitor."""
        await self.update(db, monitor_id, status=MonitorStatus.PAUSED.value)
    
    async def resume_monitor(self, db: AsyncSession, monitor_id: int) -> None:
        """Resume a paused monitor."""
        await self.update(
            db,
            monitor_id,
            status=MonitorStatus.ACTIVE.value,
            error_count=0,
            last_error=None,
        )
    
    async def count_user_monitors(
        self,
        db: AsyncSession,
        user_id: int,
    ) -> int:
        """Count monitors for a user."""
        result = await db.execute(
            select(func.count(Monitor.id)).where(Monitor.user_id == user_id)
        )
        return result.scalar() or 0


# ============================================
# DataPoint CRUD
# ============================================

class CRUDDataPoint(CRUDBase):
    """CRUD operations for DataPoint model."""
    
    def __init__(self):
        super().__init__(DataPoint)
    
    async def get_monitor_data(
        self,
        db: AsyncSession,
        monitor_id: int,
        limit: int = 100,
        since: Optional[datetime] = None,
    ) -> Sequence[DataPoint]:
        """Get data points for a monitor."""
        query = select(DataPoint).where(DataPoint.monitor_id == monitor_id)
        
        if since:
            query = query.where(DataPoint.created_at >= since)
        
        result = await db.execute(
            query.order_by(DataPoint.created_at.desc()).limit(limit)
        )
        return result.scalars().all()
    
    async def get_latest(
        self,
        db: AsyncSession,
        monitor_id: int,
    ) -> Optional[DataPoint]:
        """Get latest data point for a monitor."""
        result = await db.execute(
            select(DataPoint)
            .where(DataPoint.monitor_id == monitor_id)
            .order_by(DataPoint.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
    
    async def add_data_point(
        self,
        db: AsyncSession,
        monitor_id: int,
        value: str,
        numeric_value: Optional[float] = None,
        metadata: Optional[dict] = None,
    ) -> DataPoint:
        """Add new data point."""
        return await self.create(
            db,
            monitor_id=monitor_id,
            value=value,
            numeric_value=numeric_value,
            metadata=metadata,
        )
    
    async def cleanup_old_data(
        self,
        db: AsyncSession,
        days: int = 90,
    ) -> int:
        """Delete data points older than N days."""
        threshold = utc_now() - timedelta(days=days)
        result = await db.execute(
            delete(DataPoint).where(DataPoint.created_at < threshold)
        )
        return result.rowcount


# ============================================
# NotificationLog CRUD
# ============================================

class CRUDNotificationLog(CRUDBase):
    """CRUD operations for NotificationLog model."""
    
    def __init__(self):
        super().__init__(NotificationLog)
    
    async def log_notification(
        self,
        db: AsyncSession,
        user_id: int,
        channel: str,
        title: str,
        message: str,
        priority: str = "normal",
        monitor_id: Optional[int] = None,
        sent: bool = True,
        error: Optional[str] = None,
    ) -> NotificationLog:
        """Log a notification."""
        return await self.create(
            db,
            user_id=user_id,
            monitor_id=monitor_id,
            channel=channel,
            priority=priority,
            title=title,
            message=message,
            sent=sent,
            sent_at=utc_now() if sent else None,
            error=error,
        )
    
    async def get_user_notifications(
        self,
        db: AsyncSession,
        user_id: int,
        limit: int = 50,
    ) -> Sequence[NotificationLog]:
        """Get recent notifications for a user."""
        result = await db.execute(
            select(NotificationLog)
            .where(NotificationLog.user_id == user_id)
            .order_by(NotificationLog.created_at.desc())
            .limit(limit)
        )
        return result.scalars().all()
    
    async def count_user_notifications_today(
        self,
        db: AsyncSession,
        user_id: int,
    ) -> int:
        """Count notifications sent today for a user."""
        today_start = utc_now().replace(hour=0, minute=0, second=0, microsecond=0)
        result = await db.execute(
            select(func.count(NotificationLog.id)).where(
                and_(
                    NotificationLog.user_id == user_id,
                    NotificationLog.sent == True,
                    NotificationLog.created_at >= today_start,
                )
            )
        )
        return result.scalar() or 0
    
    async def get_failed_notifications(
        self,
        db: AsyncSession,
        limit: int = 100,
    ) -> Sequence[NotificationLog]:
        """Get failed notifications for retry."""
        result = await db.execute(
            select(NotificationLog)
            .where(
                and_(
                    NotificationLog.sent == False,
                    NotificationLog.retry_count < 3,
                )
            )
            .order_by(NotificationLog.created_at.asc())
            .limit(limit)
        )
        return result.scalars().all()


# ============================================
# JobPosting CRUD
# ============================================

class CRUDJobPosting(CRUDBase):
    """CRUD operations for JobPosting model."""
    
    def __init__(self):
        super().__init__(JobPosting)
    
    async def get_or_create(
        self,
        db: AsyncSession,
        monitor_id: int,
        external_id: str,
        **kwargs: Any,
    ) -> tuple[JobPosting, bool]:
        """Get existing or create new job posting."""
        result = await db.execute(
            select(JobPosting).where(
                and_(
                    JobPosting.monitor_id == monitor_id,
                    JobPosting.external_id == external_id,
                )
            )
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            return existing, False
        
        job = await self.create(
            db,
            monitor_id=monitor_id,
            external_id=external_id,
            **kwargs,
        )
        return job, True
    
    async def get_unnotified(
        self,
        db: AsyncSession,
        monitor_id: int,
    ) -> Sequence[JobPosting]:
        """Get unnotified job postings."""
        result = await db.execute(
            select(JobPosting).where(
                and_(
                    JobPosting.monitor_id == monitor_id,
                    JobPosting.is_notified == False,
                )
            )
        )
        return result.scalars().all()
    
    async def mark_notified(
        self,
        db: AsyncSession,
        job_ids: List[int],
    ) -> None:
        """Mark jobs as notified."""
        await db.execute(
            update(JobPosting)
            .where(JobPosting.id.in_(job_ids))
            .values(is_notified=True)
        )


# ============================================
# NewsArticle CRUD
# ============================================

class CRUDNewsArticle(CRUDBase):
    """CRUD operations for NewsArticle model."""
    
    def __init__(self):
        super().__init__(NewsArticle)
    
    async def get_or_create(
        self,
        db: AsyncSession,
        monitor_id: int,
        external_id: str,
        **kwargs: Any,
    ) -> tuple[NewsArticle, bool]:
        """Get existing or create new news article."""
        result = await db.execute(
            select(NewsArticle).where(
                and_(
                    NewsArticle.monitor_id == monitor_id,
                    NewsArticle.external_id == external_id,
                )
            )
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            return existing, False
        
        article = await self.create(
            db,
            monitor_id=monitor_id,
            external_id=external_id,
            **kwargs,
        )
        return article, True
    
    async def get_unnotified(
        self,
        db: AsyncSession,
        monitor_id: int,
    ) -> Sequence[NewsArticle]:
        """Get unnotified news articles."""
        result = await db.execute(
            select(NewsArticle).where(
                and_(
                    NewsArticle.monitor_id == monitor_id,
                    NewsArticle.is_notified == False,
                )
            )
        )
        return result.scalars().all()


# ============================================
# SystemStats CRUD
# ============================================

class CRUDSystemStats(CRUDBase):
    """CRUD operations for SystemStats model."""
    
    def __init__(self):
        super().__init__(SystemStats)
    
    async def record_stat(
        self,
        db: AsyncSession,
        stat_type: str,
        stat_value: float,
        metadata: Optional[dict] = None,
    ) -> SystemStats:
        """Record a system stat."""
        return await self.create(
            db,
            stat_type=stat_type,
            stat_value=stat_value,
            metadata=metadata,
        )
    
    async def get_stats(
        self,
        db: AsyncSession,
        stat_type: str,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> Sequence[SystemStats]:
        """Get stats of a specific type."""
        query = select(SystemStats).where(SystemStats.stat_type == stat_type)
        
        if since:
            query = query.where(SystemStats.created_at >= since)
        
        result = await db.execute(
            query.order_by(SystemStats.created_at.desc()).limit(limit)
        )
        return result.scalars().all()


# ============================================
# CRUD Instances
# ============================================

user_crud = CRUDUser()
monitor_crud = CRUDMonitor()
data_point_crud = CRUDDataPoint()
notification_crud = CRUDNotificationLog()
job_crud = CRUDJobPosting()
news_crud = CRUDNewsArticle()
stats_crud = CRUDSystemStats()


# ============================================
# Helper Functions (for backward compatibility)
# ============================================

async def get_user(db: AsyncSession, user_id: int) -> Optional[User]:
    """Get user by ID."""
    return await user_crud.get(db, user_id)


async def get_user_by_telegram_id(db: AsyncSession, telegram_id: int) -> Optional[User]:
    """Get user by Telegram ID."""
    return await user_crud.get_by_telegram_id(db, telegram_id)


async def create_user(
    db: AsyncSession,
    telegram_id: int,
    username: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    role: UserRole = UserRole.USER,
    **kwargs,
) -> User:
    """Create a new user."""
    return await user_crud.create(
        db,
        telegram_id=telegram_id,
        username=username,
        first_name=first_name,
        last_name=last_name,
        role=role.value if isinstance(role, UserRole) else role,
        **kwargs,
    )


async def update_user(db: AsyncSession, user_id: int, **kwargs) -> Optional[User]:
    """Update a user."""
    return await user_crud.update(db, user_id, **kwargs)


async def get_all_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> Sequence[User]:
    """Get all users."""
    return await user_crud.get_multi(db, skip=skip, limit=limit)


async def get_monitor(db: AsyncSession, monitor_id: int) -> Optional[Monitor]:
    """Get monitor by ID."""
    return await monitor_crud.get(db, monitor_id)


async def get_user_monitors(
    db: AsyncSession,
    user_id: int,
    status: Optional[MonitorStatus] = None,
    type: Optional[MonitorType] = None,
    skip: int = 0,
    limit: int = 100,
) -> Sequence[Monitor]:
    """Get user's monitors."""
    return await monitor_crud.get_user_monitors(db, user_id)


async def create_monitor(
    db: AsyncSession,
    user_id: int,
    name: str,
    type: MonitorType,
    url: Optional[str] = None,
    config: Optional[dict] = None,
    check_interval: int = 60,
    **kwargs,
) -> Monitor:
    """Create a new monitor."""
    return await monitor_crud.create(
        db,
        user_id=user_id,
        name=name,
        type=type.value if isinstance(type, MonitorType) else type,
        url=url,
        config=config or {},
        check_interval=check_interval,
        **kwargs,
    )


async def update_monitor(db: AsyncSession, monitor_id: int, **kwargs) -> Optional[Monitor]:
    """Update a monitor."""
    # Convert enum values
    if "status" in kwargs and isinstance(kwargs["status"], MonitorStatus):
        kwargs["status"] = kwargs["status"].value
    if "type" in kwargs and isinstance(kwargs["type"], MonitorType):
        kwargs["type"] = kwargs["type"].value
    return await monitor_crud.update(db, monitor_id, **kwargs)


async def delete_monitor(db: AsyncSession, monitor_id: int) -> bool:
    """Delete a monitor."""
    return await monitor_crud.delete(db, monitor_id)


async def get_user_notifications(
    db: AsyncSession,
    user_id: int,
    skip: int = 0,
    limit: int = 100,
) -> Sequence[NotificationLog]:
    """Get user's notifications."""
    return await notification_crud.get_user_notifications(db, user_id, limit=limit)


async def create_notification_log(
    db: AsyncSession,
    user_id: int,
    monitor_id: Optional[int] = None,
    channel: str = "telegram",
    message: str = "",
    status: str = "sent",
    **kwargs,
) -> NotificationLog:
    """Create notification log."""
    return await notification_crud.create(
        db,
        user_id=user_id,
        monitor_id=monitor_id,
        channel=channel,
        message=message,
        status=status,
        **kwargs,
    )


async def get_monitor_data_points(
    db: AsyncSession,
    monitor_id: int,
    since: Optional[datetime] = None,
    skip: int = 0,
    limit: int = 100,
) -> Sequence[DataPoint]:
    """Get data points for a monitor."""
    return await data_point_crud.get_monitor_data(db, monitor_id, since=since, limit=limit)


async def create_data_point(
    db: AsyncSession,
    monitor_id: int,
    value: str,
    numeric_value: Optional[float] = None,
    metadata: Optional[dict] = None,
) -> DataPoint:
    """Create a data point."""
    return await data_point_crud.create(
        db,
        monitor_id=monitor_id,
        value=value,
        numeric_value=numeric_value,
        extra_data=metadata,
    )
