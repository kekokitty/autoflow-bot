"""
AutoFlow Bot - Scheduled Tasks
Celery tasks for background processing
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from celery import shared_task

from tasks.celery_app import celery_app
from config.settings import settings
from utils.logger import logger


def run_async(coro):
    """Run async function in sync context."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3)
def check_due_monitors(self):
    """Check all monitors that are due for checking."""
    logger.info("Starting scheduled monitor check...")
    
    async def _check_monitors():
        from database.session import get_session
        from database import crud
        from database.models import MonitorStatus
        
        async with get_session() as session:
            monitors = await crud.get_due_monitors(session)
            
            logger.info(f"Found {len(monitors)} monitors due for checking")
            
            for monitor in monitors:
                # Schedule individual monitor check
                check_monitor.delay(monitor.id)
    
    run_async(_check_monitors())
    return {"status": "completed"}


@celery_app.task(bind=True, max_retries=3)
def check_monitor(self, monitor_id: int):
    """Check a single monitor and process results."""
    logger.info(f"Checking monitor {monitor_id}")
    
    async def _check():
        from database.session import get_session
        from database import crud
        from database.models import MonitorType, MonitorStatus
        from scrapers import EcommerceScraper, JobScraper, NewsScraper
        from processors import PriceAnalyzer, TrendDetector
        from notifications import NotificationRouter, Notification
        
        async with get_session() as session:
            monitor = await crud.get_monitor(session, monitor_id)
            
            if not monitor:
                logger.warning(f"Monitor {monitor_id} not found")
                return
            
            if monitor.status != MonitorStatus.ACTIVE:
                logger.debug(f"Monitor {monitor_id} is not active")
                return
            
            try:
                # Get appropriate scraper
                scraper = None
                result = None
                
                if monitor.type == MonitorType.PRICE:
                    scraper = EcommerceScraper()
                    result = await scraper.scrape(monitor.url)
                    
                    if result:
                        # Analyze price
                        analyzer = PriceAnalyzer()
                        data_points = await crud.get_monitor_data_points(
                            session, monitor_id, limit=100
                        )
                        
                        history = [
                            {"value": dp.numeric_value, "timestamp": dp.created_at}
                            for dp in data_points if dp.numeric_value
                        ]
                        
                        alert = analyzer.analyze(result, history)
                        
                        if alert:
                            # Send notification
                            await send_notification.delay(
                                monitor.user_id,
                                monitor_id,
                                alert.dict(),
                            )
                
                elif monitor.type == MonitorType.JOB:
                    scraper = JobScraper()
                    config = monitor.config or {}
                    result = await scraper.scrape(
                        monitor.url,
                        keywords=config.get("keywords", []),
                    )
                    
                    if result:
                        # Check for new jobs
                        for job in result:
                            existing = await crud.get_job_by_url(session, job.url)
                            if not existing:
                                await crud.create_job_posting(
                                    session,
                                    monitor_id=monitor_id,
                                    **job.dict(),
                                )
                                # Send notification
                                await send_notification.delay(
                                    monitor.user_id,
                                    monitor_id,
                                    {"type": "new_job", "job": job.dict()},
                                )
                
                elif monitor.type == MonitorType.NEWS:
                    scraper = NewsScraper()
                    config = monitor.config or {}
                    result = await scraper.scrape(
                        monitor.url,
                        keywords=config.get("keywords", []),
                    )
                    
                    if result:
                        for article in result:
                            existing = await crud.get_article_by_url(session, article.url)
                            if not existing:
                                await crud.create_news_article(
                                    session,
                                    monitor_id=monitor_id,
                                    **article.dict(),
                                )
                                await send_notification.delay(
                                    monitor.user_id,
                                    monitor_id,
                                    {"type": "new_article", "article": article.dict()},
                                )
                
                elif monitor.type == MonitorType.STOCK:
                    from scrapers import StockScraper
                    scraper = StockScraper()
                    config = monitor.config or {}
                    symbol = config.get("symbol", "")
                    
                    if not symbol:
                        raise ValueError("No symbol configured for stock monitor")
                    
                    result = await scraper.scrape(symbol, monitor_type="stock")
                    
                    if result and result.success:
                        data = result.data
                        display_value = data.get("display_value", f"${data.get('price', 0):,.2f}")
                        
                        # Save data point
                        await crud.create_data_point(
                            session,
                            monitor_id=monitor_id,
                            value=display_value,
                            numeric_value=data.get("price"),
                            extra_data={
                                "symbol": data.get("symbol"),
                                "change_percent": data.get("change_percent_24h"),
                                "volume": data.get("volume"),
                            },
                        )
                        
                        # Check for significant price changes
                        previous_points = await crud.get_monitor_data_points(
                            session, monitor_id, limit=2
                        )
                        
                        if len(previous_points) > 1:
                            prev_price = previous_points[1].numeric_value
                            current_price = data.get("price")
                            
                            if prev_price and current_price:
                                change_percent = ((current_price - prev_price) / prev_price) * 100
                                
                                # Alert on significant changes (>5%)
                                if abs(change_percent) >= 5:
                                    await send_notification.delay(
                                        monitor.user_id,
                                        monitor_id,
                                        {
                                            "type": "price_change",
                                            "symbol": symbol,
                                            "old_price": prev_price,
                                            "new_price": current_price,
                                            "change_percent": change_percent,
                                            "message": f"📈 {symbol}: {change_percent:+.2f}% change ({prev_price:.2f} → {current_price:.2f})",
                                        },
                                    )
                        
                        # Update monitor with last value
                        await crud.update_monitor(
                            session,
                            monitor_id,
                            last_value=display_value,
                            last_checked_at=datetime.utcnow(),
                            error_count=0,
                        )
                    else:
                        raise ValueError(result.error if result else "Failed to fetch stock price")
                
                # Update monitor status (if not already updated)
                if monitor.type != MonitorType.STOCK:
                    await crud.update_monitor(
                        session,
                        monitor_id,
                        last_checked_at=datetime.utcnow(),
                        error_count=0,
                    )
                
            except Exception as e:
                logger.error(f"Error checking monitor {monitor_id}: {e}")
                
                # Increment error count
                await crud.update_monitor(
                    session,
                    monitor_id,
                    error_count=monitor.error_count + 1,
                    last_error=str(e),
                )
                
                # Pause after too many errors
                if monitor.error_count >= settings.max_error_count:
                    await crud.update_monitor(
                        session,
                        monitor_id,
                        status=MonitorStatus.ERROR,
                    )
                    logger.warning(f"Monitor {monitor_id} paused due to repeated errors")
                
                raise
    
    try:
        run_async(_check())
        return {"status": "success", "monitor_id": monitor_id}
    except Exception as e:
        logger.error(f"Monitor check failed: {e}")
        raise self.retry(exc=e, countdown=60)


@celery_app.task(bind=True, max_retries=3)
def send_notification(self, user_id: int, monitor_id: int, data: dict):
    """Send notification to user through all configured channels."""
    logger.info(f"Sending notification for monitor {monitor_id} to user {user_id}")
    
    async def _send():
        from database.session import get_session
        from database import crud
        from notifications import NotificationRouter, Notification
        
        async with get_session() as session:
            user = await crud.get_user(session, user_id)
            
            if not user or not user.is_subscribed:
                logger.debug(f"Notifications disabled for user {user_id}")
                return
            
            monitor = await crud.get_monitor(session, monitor_id)
            if not monitor:
                return
            
            # Build notification
            notification = Notification(
                title=f"Alert: {monitor.name}",
                message=_format_notification_message(data),
                data=data,
                priority="high" if data.get("type") == "price_drop" else "normal",
            )
            
            # Send through router
            router = NotificationRouter()
            
            # Telegram
            if user.telegram_id:
                await router.send(
                    notification,
                    channel="telegram",
                    chat_id=user.telegram_id,
                )
            
            # Discord (if configured)
            discord_webhook = user.settings.get("discord_webhook") if user.settings else None
            if discord_webhook:
                await router.send(
                    notification,
                    channel="discord",
                    webhook_url=discord_webhook,
                )
            
            # Email (if configured)
            if user.email:
                await router.send(
                    notification,
                    channel="email",
                    to_email=user.email,
                )
            
            # Log notification
            await crud.create_notification_log(
                session,
                user_id=user_id,
                monitor_id=monitor_id,
                channel="telegram",
                message=notification.message,
                status="sent",
            )
    
    try:
        run_async(_send())
        return {"status": "sent"}
    except Exception as e:
        logger.error(f"Failed to send notification: {e}")
        raise self.retry(exc=e, countdown=30)


def _format_notification_message(data: dict) -> str:
    """Format notification message based on data type."""
    notification_type = data.get("type", "generic")
    
    if notification_type == "price_drop":
        return (
            f"💰 Price Drop Alert!\n"
            f"Product: {data.get('product', 'Unknown')}\n"
            f"Old: ${data.get('old_price', 'N/A')}\n"
            f"New: ${data.get('new_price', 'N/A')}\n"
            f"Drop: {data.get('percentage', 0):.1f}%"
        )
    
    elif notification_type == "new_job":
        job = data.get("job", {})
        return (
            f"💼 New Job Alert!\n"
            f"Title: {job.get('title', 'Unknown')}\n"
            f"Company: {job.get('company', 'Unknown')}\n"
            f"Location: {job.get('location', 'Remote')}"
        )
    
    elif notification_type == "new_article":
        article = data.get("article", {})
        return (
            f"📰 News Alert!\n"
            f"Title: {article.get('title', 'Unknown')}\n"
            f"Source: {article.get('source', 'Unknown')}"
        )
    
    return data.get("message", "New alert from AutoFlow Bot")


@celery_app.task
def cleanup_old_data():
    """Clean up old data points and notifications."""
    logger.info("Starting data cleanup...")
    
    async def _cleanup():
        from database.session import get_session
        from database import crud
        
        async with get_session() as session:
            # Delete data points older than 90 days
            cutoff = datetime.utcnow() - timedelta(days=90)
            deleted_points = await crud.delete_old_data_points(session, cutoff)
            
            # Delete notifications older than 30 days
            notif_cutoff = datetime.utcnow() - timedelta(days=30)
            deleted_notifications = await crud.delete_old_notifications(session, notif_cutoff)
            
            logger.info(
                f"Cleanup complete: {deleted_points} data points, "
                f"{deleted_notifications} notifications deleted"
            )
    
    run_async(_cleanup())
    return {"status": "completed"}


@celery_app.task
def generate_daily_reports():
    """Generate and send daily summary reports to users."""
    logger.info("Generating daily reports...")
    
    async def _generate():
        from database.session import get_session
        from database import crud
        
        async with get_session() as session:
            users = await crud.get_users_with_daily_reports(session)
            
            for user in users:
                try:
                    # Generate user-specific report
                    report = await _generate_user_report(session, user)
                    
                    if report:
                        send_notification.delay(
                            user.id,
                            None,
                            {"type": "daily_report", "report": report},
                        )
                except Exception as e:
                    logger.error(f"Failed to generate report for user {user.id}: {e}")
    
    run_async(_generate())
    return {"status": "completed"}


async def _generate_user_report(session, user) -> Optional[dict]:
    """Generate daily report for a user."""
    from database import crud
    from database.models import MonitorStatus
    
    monitors = await crud.get_user_monitors(session, user.id)
    if not monitors:
        return None
    
    yesterday = datetime.utcnow() - timedelta(days=1)
    
    active = sum(1 for m in monitors if m.status == MonitorStatus.ACTIVE)
    alerts_24h = await crud.count_user_notifications(session, user.id, since=yesterday)
    
    return {
        "date": datetime.utcnow().strftime("%Y-%m-%d"),
        "total_monitors": len(monitors),
        "active_monitors": active,
        "alerts_24h": alerts_24h,
    }


@celery_app.task
def system_health_check():
    """Perform system health check."""
    logger.info("Running system health check...")
    
    health = {
        "timestamp": datetime.utcnow().isoformat(),
        "status": "healthy",
        "checks": {},
    }
    
    # Check database connection
    async def check_db():
        from database.session import get_session
        async with get_session() as session:
            await session.execute("SELECT 1")
            return True
    
    try:
        run_async(check_db())
        health["checks"]["database"] = "ok"
    except Exception as e:
        health["checks"]["database"] = f"error: {e}"
        health["status"] = "unhealthy"
    
    # Check Redis connection
    try:
        from redis import Redis
        redis = Redis.from_url(settings.redis_url)
        redis.ping()
        health["checks"]["redis"] = "ok"
    except Exception as e:
        health["checks"]["redis"] = f"error: {e}"
        health["status"] = "unhealthy"
    
    if health["status"] == "unhealthy":
        logger.error(f"System health check failed: {health}")
    else:
        logger.debug(f"System health check passed: {health}")
    
    return health


@celery_app.task
def update_system_stats():
    """Update system statistics."""
    logger.info("Updating system stats...")
    
    async def _update():
        from database.session import get_session
        from database import crud
        
        async with get_session() as session:
            # Count users
            users = await crud.get_all_users(session)
            total_users = len(users)
            
            # Count monitors
            monitors_count = await crud.count_all_monitors(session)
            
            # Count notifications sent today
            today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            notifications_today = await crud.count_notifications_since(session, today)
            
            # Save stats
            await crud.create_system_stats(
                session,
                total_users=total_users,
                total_monitors=monitors_count,
                notifications_sent=notifications_today,
            )
            
            logger.info(
                f"Stats updated: {total_users} users, {monitors_count} monitors, "
                f"{notifications_today} notifications today"
            )
    
    run_async(_update())
    return {"status": "completed"}
