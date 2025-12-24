"""
AutoFlow Bot - Database Tests
Test database models and CRUD operations
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import (
    User, Monitor, DataPoint, NotificationLog,
    MonitorType, MonitorStatus, UserRole,
)
from database import crud


class TestUserCRUD:
    """Tests for User CRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_user(self, db_session: AsyncSession):
        """Test user creation."""
        user = await crud.create_user(
            db_session,
            telegram_id=111222333,
            username="newuser",
            first_name="New",
            last_name="User",
        )
        
        assert user.id is not None
        assert user.telegram_id == 111222333
        assert user.username == "newuser"
        assert user.role == UserRole.USER
    
    @pytest.mark.asyncio
    async def test_get_user_by_telegram_id(self, db_session: AsyncSession, test_user: User):
        """Test getting user by Telegram ID."""
        user = await crud.get_user_by_telegram_id(db_session, test_user.telegram_id)
        
        assert user is not None
        assert user.id == test_user.id
        assert user.username == test_user.username
    
    @pytest.mark.asyncio
    async def test_get_user_not_found(self, db_session: AsyncSession):
        """Test getting non-existent user."""
        user = await crud.get_user_by_telegram_id(db_session, 999999999)
        assert user is None
    
    @pytest.mark.asyncio
    async def test_update_user(self, db_session: AsyncSession, test_user: User):
        """Test user update."""
        updated = await crud.update_user(
            db_session,
            test_user.id,
            first_name="Updated",
            notifications_enabled=False,
        )
        
        assert updated.first_name == "Updated"
        assert updated.notifications_enabled is False


class TestMonitorCRUD:
    """Tests for Monitor CRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_monitor(self, db_session: AsyncSession, test_user: User):
        """Test monitor creation."""
        monitor = await crud.create_monitor(
            db_session,
            user_id=test_user.id,
            name="Price Monitor",
            type=MonitorType.PRICE,
            url="https://example.com/product",
            check_interval=30,
        )
        
        assert monitor.id is not None
        assert monitor.name == "Price Monitor"
        assert monitor.type == MonitorType.PRICE
        assert monitor.status == MonitorStatus.ACTIVE
    
    @pytest.mark.asyncio
    async def test_get_user_monitors(self, db_session: AsyncSession, test_user: User, test_monitor: Monitor):
        """Test getting user's monitors."""
        monitors = await crud.get_user_monitors(db_session, test_user.id)
        
        assert len(monitors) >= 1
        assert any(m.id == test_monitor.id for m in monitors)
    
    @pytest.mark.asyncio
    async def test_update_monitor_status(self, db_session: AsyncSession, test_monitor: Monitor):
        """Test updating monitor status."""
        updated = await crud.update_monitor(
            db_session,
            test_monitor.id,
            status=MonitorStatus.PAUSED,
        )
        
        assert updated.status == MonitorStatus.PAUSED
    
    @pytest.mark.asyncio
    async def test_delete_monitor(self, db_session: AsyncSession, test_user: User):
        """Test monitor deletion."""
        # Create a monitor to delete
        monitor = await crud.create_monitor(
            db_session,
            user_id=test_user.id,
            name="To Delete",
            type=MonitorType.WEBSITE,
            url="https://example.com",
        )
        
        monitor_id = monitor.id
        await crud.delete_monitor(db_session, monitor_id)
        
        deleted = await crud.get_monitor(db_session, monitor_id)
        assert deleted is None


class TestDataPointCRUD:
    """Tests for DataPoint CRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_data_point(self, db_session: AsyncSession, test_monitor: Monitor):
        """Test data point creation."""
        data_point = await crud.create_data_point(
            db_session,
            monitor_id=test_monitor.id,
            value="99.99",
            numeric_value=99.99,
            metadata={"currency": "USD"},
        )
        
        assert data_point.id is not None
        assert data_point.value == "99.99"
        assert data_point.numeric_value == 99.99
    
    @pytest.mark.asyncio
    async def test_get_monitor_data_points(self, db_session: AsyncSession, test_monitor: Monitor):
        """Test getting monitor data points."""
        # Create some data points
        for i in range(5):
            await crud.create_data_point(
                db_session,
                monitor_id=test_monitor.id,
                value=str(100 - i),
                numeric_value=float(100 - i),
            )
        
        data_points = await crud.get_monitor_data_points(
            db_session,
            test_monitor.id,
            limit=10,
        )
        
        assert len(data_points) == 5


class TestNotificationCRUD:
    """Tests for Notification CRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_notification_log(self, db_session: AsyncSession, test_user: User, test_monitor: Monitor):
        """Test notification log creation."""
        notification = await crud.create_notification_log(
            db_session,
            user_id=test_user.id,
            monitor_id=test_monitor.id,
            channel="telegram",
            message="Test notification",
            status="sent",
        )
        
        assert notification.id is not None
        assert notification.channel == "telegram"
        assert notification.status == "sent"
    
    @pytest.mark.asyncio
    async def test_get_user_notifications(self, db_session: AsyncSession, test_user: User, test_monitor: Monitor):
        """Test getting user notifications."""
        # Create some notifications
        for i in range(3):
            await crud.create_notification_log(
                db_session,
                user_id=test_user.id,
                monitor_id=test_monitor.id,
                channel="telegram",
                message=f"Notification {i}",
                status="sent",
            )
        
        notifications = await crud.get_user_notifications(
            db_session,
            test_user.id,
            limit=10,
        )
        
        assert len(notifications) == 3
