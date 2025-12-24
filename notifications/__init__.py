"""
AutoFlow Bot - Notifications Module
"""

from notifications.base_notifier import (
    BaseNotifier,
    Notification,
    NotificationPriority,
    NotificationResult,
    NotificationRouter,
    notification_router,
)
from notifications.discord_notifier import DiscordNotifier
from notifications.email_notifier import EmailNotifier
from notifications.telegram_notifier import TelegramNotifier

__all__ = [
    # Base
    "BaseNotifier",
    "Notification",
    "NotificationPriority",
    "NotificationResult",
    "NotificationRouter",
    "notification_router",
    # Notifiers
    "TelegramNotifier",
    "DiscordNotifier",
    "EmailNotifier",
]
