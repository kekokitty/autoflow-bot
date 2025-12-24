"""
AutoFlow Bot - Base Notifier
Abstract base class for notification channels
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from loguru import logger


class NotificationPriority(str, Enum):
    """Notification priority levels."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Notification:
    """Container for notification data."""
    title: str
    message: str
    priority: NotificationPriority = NotificationPriority.NORMAL
    channel: str = "telegram"
    recipient: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "title": self.title,
            "message": self.message,
            "priority": self.priority.value,
            "channel": self.channel,
            "recipient": self.recipient,
            "url": self.url,
            "image_url": self.image_url,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class NotificationResult:
    """Result of a notification attempt."""
    success: bool
    channel: str
    recipient: str
    message_id: Optional[str] = None
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "channel": self.channel,
            "recipient": self.recipient,
            "message_id": self.message_id,
            "error": self.error,
            "timestamp": self.timestamp.isoformat(),
        }


class BaseNotifier(ABC):
    """Abstract base class for notification channels."""
    
    def __init__(self, channel_name: str):
        self.channel_name = channel_name
        self.enabled = True
        self._rate_limiter = None
    
    @abstractmethod
    async def send(
        self,
        notification: Notification,
        recipient: str,
    ) -> NotificationResult:
        """Send notification to recipient."""
        pass
    
    @abstractmethod
    async def send_batch(
        self,
        notifications: List[Notification],
        recipients: List[str],
    ) -> List[NotificationResult]:
        """Send notifications to multiple recipients."""
        pass
    
    async def is_available(self) -> bool:
        """Check if notification channel is available."""
        return self.enabled
    
    def format_message(
        self,
        notification: Notification,
        format_type: str = "text",
    ) -> str:
        """Format notification message."""
        if format_type == "markdown":
            return self._format_markdown(notification)
        elif format_type == "html":
            return self._format_html(notification)
        return self._format_plain(notification)
    
    def _format_plain(self, notification: Notification) -> str:
        """Format as plain text."""
        lines = [notification.title, "", notification.message]
        if notification.url:
            lines.extend(["", f"Link: {notification.url}"])
        return "\n".join(lines)
    
    def _format_markdown(self, notification: Notification) -> str:
        """Format as Markdown."""
        lines = [f"**{notification.title}**", "", notification.message]
        if notification.url:
            lines.extend(["", f"[Open Link]({notification.url})"])
        return "\n".join(lines)
    
    def _format_html(self, notification: Notification) -> str:
        """Format as HTML."""
        html = f"<h2>{notification.title}</h2>"
        html += f"<p>{notification.message}</p>"
        if notification.url:
            html += f'<p><a href="{notification.url}">Open Link</a></p>'
        return html
    
    def get_priority_emoji(self, priority: NotificationPriority) -> str:
        """Get emoji for priority level."""
        emojis = {
            NotificationPriority.LOW: "ℹ️",
            NotificationPriority.NORMAL: "📢",
            NotificationPriority.HIGH: "⚠️",
            NotificationPriority.CRITICAL: "🚨",
        }
        return emojis.get(priority, "📢")


class NotificationRouter:
    """Route notifications to appropriate channels."""
    
    def __init__(self):
        self.channels: Dict[str, BaseNotifier] = {}
        self.priority_routing: Dict[NotificationPriority, List[str]] = {
            NotificationPriority.LOW: ["telegram"],
            NotificationPriority.NORMAL: ["telegram"],
            NotificationPriority.HIGH: ["telegram", "discord"],
            NotificationPriority.CRITICAL: ["telegram", "discord", "email"],
        }
    
    def register_channel(self, name: str, notifier: BaseNotifier) -> None:
        """Register a notification channel."""
        self.channels[name] = notifier
        logger.info(f"Registered notification channel: {name}")
    
    def unregister_channel(self, name: str) -> None:
        """Unregister a notification channel."""
        if name in self.channels:
            del self.channels[name]
            logger.info(f"Unregistered notification channel: {name}")
    
    def set_priority_routing(
        self,
        priority: NotificationPriority,
        channels: List[str],
    ) -> None:
        """Set channel routing for priority level."""
        self.priority_routing[priority] = channels
    
    async def send(
        self,
        notification: Notification,
        recipient: str,
        channels: Optional[List[str]] = None,
    ) -> List[NotificationResult]:
        """Send notification through appropriate channels."""
        results = []
        
        # Determine channels to use
        if channels is None:
            channels = self.priority_routing.get(
                notification.priority,
                ["telegram"],
            )
        
        for channel_name in channels:
            channel = self.channels.get(channel_name)
            
            if not channel:
                logger.warning(f"Channel not found: {channel_name}")
                results.append(NotificationResult(
                    success=False,
                    channel=channel_name,
                    recipient=recipient,
                    error="Channel not registered",
                ))
                continue
            
            if not await channel.is_available():
                logger.warning(f"Channel not available: {channel_name}")
                results.append(NotificationResult(
                    success=False,
                    channel=channel_name,
                    recipient=recipient,
                    error="Channel not available",
                ))
                continue
            
            try:
                result = await channel.send(notification, recipient)
                results.append(result)
                
                if result.success:
                    logger.info(f"Notification sent via {channel_name} to {recipient}")
                else:
                    logger.warning(
                        f"Failed to send via {channel_name}: {result.error}"
                    )
            except Exception as e:
                logger.error(f"Error sending via {channel_name}: {e}")
                results.append(NotificationResult(
                    success=False,
                    channel=channel_name,
                    recipient=recipient,
                    error=str(e),
                ))
        
        return results
    
    async def broadcast(
        self,
        notification: Notification,
        recipients: List[str],
        channel: str = "telegram",
    ) -> List[NotificationResult]:
        """Broadcast notification to multiple recipients."""
        channel_obj = self.channels.get(channel)
        
        if not channel_obj:
            return [NotificationResult(
                success=False,
                channel=channel,
                recipient="broadcast",
                error="Channel not registered",
            )]
        
        return await channel_obj.send_batch(
            [notification] * len(recipients),
            recipients,
        )
    
    def get_available_channels(self) -> List[str]:
        """Get list of available channels."""
        return list(self.channels.keys())


# Global notification router
notification_router = NotificationRouter()
