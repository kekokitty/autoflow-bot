"""
AutoFlow Bot - Discord Notifier
Send notifications via Discord webhooks
"""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from loguru import logger

from config.settings import settings
from notifications.base_notifier import (
    BaseNotifier,
    Notification,
    NotificationPriority,
    NotificationResult,
)


class DiscordNotifier(BaseNotifier):
    """Discord notification channel using webhooks."""
    
    # Discord embed colors
    COLORS = {
        NotificationPriority.LOW: 0x808080,      # Gray
        NotificationPriority.NORMAL: 0x5865F2,   # Discord Blurple
        NotificationPriority.HIGH: 0xFFA500,     # Orange
        NotificationPriority.CRITICAL: 0xFF0000, # Red
    }
    
    def __init__(self, webhook_url: Optional[str] = None):
        super().__init__("discord")
        self.webhook_url = webhook_url or settings.discord_webhook_url
        self.enabled = bool(self.webhook_url)
    
    async def send(
        self,
        notification: Notification,
        recipient: str,  # For Discord, this is the webhook URL or can be ignored
    ) -> NotificationResult:
        """Send notification to Discord webhook."""
        if not self.webhook_url:
            return NotificationResult(
                success=False,
                channel="discord",
                recipient="webhook",
                error="Webhook URL not configured",
            )
        
        try:
            # Build embed
            embed = self._build_embed(notification)
            
            payload = {
                "embeds": [embed],
            }
            
            # Add username mention if recipient is a user ID
            if recipient and recipient != "webhook":
                payload["content"] = f"<@{recipient}>"
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=payload,
                    timeout=10.0,
                )
                response.raise_for_status()
            
            return NotificationResult(
                success=True,
                channel="discord",
                recipient=recipient or "webhook",
            )
            
        except httpx.HTTPError as e:
            logger.error(f"Discord HTTP error: {e}")
            return NotificationResult(
                success=False,
                channel="discord",
                recipient=recipient or "webhook",
                error=str(e),
            )
        except Exception as e:
            logger.error(f"Error sending Discord notification: {e}")
            return NotificationResult(
                success=False,
                channel="discord",
                recipient=recipient or "webhook",
                error=str(e),
            )
    
    async def send_batch(
        self,
        notifications: List[Notification],
        recipients: List[str],
    ) -> List[NotificationResult]:
        """Send multiple notifications."""
        results = []
        
        for notification, recipient in zip(notifications, recipients):
            result = await self.send(notification, recipient)
            results.append(result)
            
            # Rate limiting
            await asyncio.sleep(0.5)
        
        return results
    
    def _build_embed(self, notification: Notification) -> Dict[str, Any]:
        """Build Discord embed from notification."""
        embed = {
            "title": notification.title,
            "description": notification.message,
            "color": self.COLORS.get(notification.priority, 0x5865F2),
            "timestamp": datetime.utcnow().isoformat(),
            "footer": {
                "text": "AutoFlow Bot",
            },
        }
        
        # Add URL if present
        if notification.url:
            embed["url"] = notification.url
        
        # Add image if present
        if notification.image_url:
            embed["thumbnail"] = {"url": notification.image_url}
        
        # Add fields from metadata
        if notification.metadata:
            fields = []
            for key, value in notification.metadata.items():
                if value is not None:
                    fields.append({
                        "name": key.replace("_", " ").title(),
                        "value": str(value),
                        "inline": True,
                    })
            
            if fields:
                embed["fields"] = fields[:25]  # Discord limit
        
        return embed
    
    async def send_price_alert(
        self,
        product_name: str,
        current_price: float,
        previous_price: float,
        change_percentage: float,
        url: str,
        currency: str = "USD",
        image_url: Optional[str] = None,
    ) -> NotificationResult:
        """Send formatted price alert to Discord."""
        currency_symbols = {"USD": "$", "EUR": "€", "GBP": "£", "TRY": "₺"}
        symbol = currency_symbols.get(currency, currency)
        
        if change_percentage < 0:
            color = 0x00FF00  # Green for price drop
            title = "🔔 Price Drop Alert!"
            direction = "↓"
        else:
            color = 0xFF6600  # Orange for price increase
            title = "📈 Price Increase Alert"
            direction = "↑"
        
        savings = previous_price - current_price if change_percentage < 0 else 0
        
        embed = {
            "title": title,
            "description": f"**{product_name}**",
            "color": color,
            "url": url,
            "fields": [
                {"name": "Previous Price", "value": f"{symbol}{previous_price:,.2f}", "inline": True},
                {"name": "Current Price", "value": f"{symbol}{current_price:,.2f}", "inline": True},
                {"name": "Change", "value": f"{change_percentage:+.1f}% {direction}", "inline": True},
            ],
            "timestamp": datetime.utcnow().isoformat(),
            "footer": {"text": "AutoFlow Bot - Price Monitor"},
        }
        
        if savings > 0:
            embed["fields"].append({
                "name": "💵 You Save",
                "value": f"{symbol}{savings:,.2f}",
                "inline": True,
            })
        
        if image_url:
            embed["thumbnail"] = {"url": image_url}
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json={"embeds": [embed]},
                    timeout=10.0,
                )
                response.raise_for_status()
            
            return NotificationResult(success=True, channel="discord", recipient="webhook")
        except Exception as e:
            return NotificationResult(success=False, channel="discord", recipient="webhook", error=str(e))
    
    async def send_job_alert(
        self,
        title: str,
        company: str,
        location: str,
        salary: Optional[str],
        url: str,
        remote: bool = False,
        posted_at: Optional[str] = None,
    ) -> NotificationResult:
        """Send formatted job alert to Discord."""
        embed = {
            "title": "💼 New Job Match!",
            "description": f"**{title}**",
            "color": 0x0077B5,  # LinkedIn blue
            "url": url,
            "fields": [
                {"name": "🏢 Company", "value": company, "inline": True},
                {"name": "📍 Location", "value": f"{location}{'🏠' if remote else ''}", "inline": True},
            ],
            "timestamp": datetime.utcnow().isoformat(),
            "footer": {"text": "AutoFlow Bot - Job Monitor"},
        }
        
        if salary:
            embed["fields"].append({"name": "💰 Salary", "value": salary, "inline": True})
        
        if posted_at:
            embed["fields"].append({"name": "📅 Posted", "value": posted_at, "inline": True})
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json={"embeds": [embed]},
                    timeout=10.0,
                )
                response.raise_for_status()
            
            return NotificationResult(success=True, channel="discord", recipient="webhook")
        except Exception as e:
            return NotificationResult(success=False, channel="discord", recipient="webhook", error=str(e))
    
    async def send_news_digest(
        self,
        articles: List[Dict[str, Any]],
        title: str = "📰 News Digest",
    ) -> NotificationResult:
        """Send news digest with multiple articles."""
        embeds = []
        
        # Main embed
        main_embed = {
            "title": title,
            "description": f"Found {len(articles)} relevant articles",
            "color": 0x1DA1F2,  # Twitter blue
            "timestamp": datetime.utcnow().isoformat(),
        }
        embeds.append(main_embed)
        
        # Add article embeds (max 9 more, Discord limit is 10)
        for article in articles[:9]:
            sentiment_color = {
                "positive": 0x00FF00,
                "negative": 0xFF0000,
                "neutral": 0x808080,
            }
            
            article_embed = {
                "title": article.get("title", "")[:256],
                "url": article.get("url", ""),
                "description": article.get("summary", "")[:300],
                "color": sentiment_color.get(article.get("sentiment"), 0x808080),
                "footer": {"text": article.get("source", "Unknown")},
            }
            
            if article.get("image_url"):
                article_embed["thumbnail"] = {"url": article["image_url"]}
            
            embeds.append(article_embed)
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json={"embeds": embeds},
                    timeout=10.0,
                )
                response.raise_for_status()
            
            return NotificationResult(success=True, channel="discord", recipient="webhook")
        except Exception as e:
            return NotificationResult(success=False, channel="discord", recipient="webhook", error=str(e))
    
    async def is_available(self) -> bool:
        """Check if Discord webhook is available."""
        if not self.webhook_url:
            return False
        
        try:
            async with httpx.AsyncClient() as client:
                # Send a test request (get webhook info)
                response = await client.get(self.webhook_url, timeout=5.0)
                return response.status_code == 200
        except Exception:
            return False
