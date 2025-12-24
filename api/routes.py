"""
AutoFlow Bot - API Routes
FastAPI route definitions
"""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.schemas import (
    UserResponse,
    MonitorCreate,
    MonitorUpdate,
    MonitorResponse,
    DataPointResponse,
    NotificationResponse,
    StatsResponse,
    PaginatedResponse,
)
from api.dependencies import get_db, get_current_user, require_admin
from database import crud
from database.models import User, MonitorType, MonitorStatus
from utils.logger import logger


router = APIRouter()


# User endpoints

@router.get("/users/me", response_model=UserResponse, tags=["Users"])
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
):
    """Get current user information."""
    return current_user


@router.get("/users", response_model=List[UserResponse], tags=["Users"])
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    """List all users (admin only)."""
    users = await crud.get_all_users(db, skip=skip, limit=limit)
    return users


@router.get("/users/{user_id}", response_model=UserResponse, tags=["Users"])
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Get user by ID (admin only)."""
    user = await crud.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# Monitor endpoints

@router.get("/monitors", response_model=List[MonitorResponse], tags=["Monitors"])
async def list_monitors(
    status: Optional[MonitorStatus] = None,
    type: Optional[MonitorType] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user's monitors with optional filtering."""
    monitors = await crud.get_user_monitors(
        db,
        user_id=current_user.id,
        status=status,
        type=type,
        skip=skip,
        limit=limit,
    )
    return monitors


@router.post("/monitors", response_model=MonitorResponse, status_code=201, tags=["Monitors"])
async def create_monitor(
    monitor_data: MonitorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new monitor."""
    # Check monitor limit
    existing = await crud.get_user_monitors(db, current_user.id)
    from config.settings import settings
    
    if len(existing) >= settings.max_monitors_per_user:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum monitors limit ({settings.max_monitors_per_user}) reached",
        )
    
    monitor = await crud.create_monitor(
        db,
        user_id=current_user.id,
        name=monitor_data.name,
        type=monitor_data.type,
        url=monitor_data.url,
        config=monitor_data.config,
        check_interval=monitor_data.check_interval,
    )
    
    logger.info(f"Monitor created: {monitor.id} for user {current_user.id}")
    return monitor


@router.get("/monitors/{monitor_id}", response_model=MonitorResponse, tags=["Monitors"])
async def get_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get monitor by ID."""
    monitor = await crud.get_monitor(db, monitor_id)
    
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    if monitor.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return monitor


@router.put("/monitors/{monitor_id}", response_model=MonitorResponse, tags=["Monitors"])
async def update_monitor(
    monitor_id: int,
    monitor_data: MonitorUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update monitor settings."""
    monitor = await crud.get_monitor(db, monitor_id)
    
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    if monitor.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    updated = await crud.update_monitor(
        db,
        monitor_id,
        **monitor_data.model_dump(exclude_unset=True),
    )
    
    return updated


@router.delete("/monitors/{monitor_id}", status_code=204, tags=["Monitors"])
async def delete_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a monitor."""
    monitor = await crud.get_monitor(db, monitor_id)
    
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    if monitor.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    await crud.delete_monitor(db, monitor_id)
    logger.info(f"Monitor deleted: {monitor_id}")


@router.post("/monitors/{monitor_id}/pause", response_model=MonitorResponse, tags=["Monitors"])
async def pause_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Pause a monitor."""
    monitor = await crud.get_monitor(db, monitor_id)
    
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    if monitor.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    updated = await crud.update_monitor(db, monitor_id, status=MonitorStatus.PAUSED)
    return updated


@router.post("/monitors/{monitor_id}/resume", response_model=MonitorResponse, tags=["Monitors"])
async def resume_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Resume a paused monitor."""
    monitor = await crud.get_monitor(db, monitor_id)
    
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    if monitor.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    updated = await crud.update_monitor(db, monitor_id, status=MonitorStatus.ACTIVE)
    return updated


# Data points endpoints

@router.get("/monitors/{monitor_id}/data", response_model=List[DataPointResponse], tags=["Data"])
async def get_monitor_data(
    monitor_id: int,
    days: int = Query(7, ge=1, le=90),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get data points for a monitor."""
    monitor = await crud.get_monitor(db, monitor_id)
    
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    
    if monitor.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    since = datetime.utcnow() - timedelta(days=days)
    data_points = await crud.get_monitor_data_points(
        db,
        monitor_id=monitor_id,
        since=since,
        skip=skip,
        limit=limit,
    )
    
    return data_points


# Notifications endpoints

@router.get("/notifications", response_model=List[NotificationResponse], tags=["Notifications"])
async def list_notifications(
    unread_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user's notifications."""
    notifications = await crud.get_user_notifications(
        db,
        user_id=current_user.id,
        skip=skip,
        limit=limit,
    )
    return notifications


# Statistics endpoints

@router.get("/stats", response_model=StatsResponse, tags=["Statistics"])
async def get_user_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get user statistics."""
    monitors = await crud.get_user_monitors(db, current_user.id)
    notifications = await crud.get_user_notifications(db, current_user.id, limit=1000)
    
    active_monitors = sum(1 for m in monitors if m.status == MonitorStatus.ACTIVE)
    
    # Count by type
    monitors_by_type = {}
    for m in monitors:
        type_name = m.type.value
        monitors_by_type[type_name] = monitors_by_type.get(type_name, 0) + 1
    
    # Recent alerts (last 24h)
    yesterday = datetime.utcnow() - timedelta(days=1)
    recent_alerts = sum(1 for n in notifications if n.created_at > yesterday)
    
    return StatsResponse(
        total_monitors=len(monitors),
        active_monitors=active_monitors,
        monitors_by_type=monitors_by_type,
        total_notifications=len(notifications),
        recent_alerts=recent_alerts,
    )


@router.get("/stats/system", response_model=dict, tags=["Statistics"])
async def get_system_stats(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Get system-wide statistics (admin only)."""
    users = await crud.get_all_users(db)
    
    # Count active users (last 7 days)
    week_ago = datetime.utcnow() - timedelta(days=7)
    active_users = sum(
        1 for u in users
        if u.last_active_at and u.last_active_at > week_ago
    )
    
    return {
        "total_users": len(users),
        "active_users_7d": active_users,
        "timestamp": datetime.utcnow().isoformat(),
    }
