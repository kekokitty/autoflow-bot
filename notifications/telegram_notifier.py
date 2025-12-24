"""
AutoFlow Bot - Telegram Notifier
Send notifications via Telegram
"""

import asyncio
from typing import List, Optional

from loguru import logger
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import TelegramError

from config.settings import settings
from notifications.base_notifier import (
    BaseNotifier,
    Notification,
    NotificationPriority,
    NotificationResult,
)


class TelegramNotifier(BaseNotifier):
    """Telegram notification channel."""
    
    def __init__(self, bot_token: Optional[str] = None):
        super().__init__("telegram")
        self.bot_token = bot_token or settings.telegram_bot_token
        self._bot: Optional[Bot] = None
    
    @property
    def bot(self) -> Bot:
        """Get or create bot instance."""
        if self._bot is None:
            self._bot = Bot(token=self.bot_token)
        return self._bot
    
    async def send(
        self,
        notification: Notification,
        recipient: str,
    ) -> NotificationResult:
        """Send notification to Telegram user."""
        try:
            chat_id = int(recipient)
            
            # Format message
            message = self._format_telegram_message(notification)
            
            # Create inline keyboard if URL provided
            reply_markup = None
            if notification.url:
                reply_markup = InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔗 Open Link", url=notification.url)]
                ])
            
            # Send message
            if notification.image_url:
                # Send with image
                sent_message = await self.bot.send_photo(
                    chat_id=chat_id,
                    photo=notification.image_url,
                    caption=message,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=reply_markup,
                )
            else:
                # Send text only
                sent_message = await self.bot.send_message(
                    chat_id=chat_id,
                    text=message,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=reply_markup,
                    disable_web_page_preview=False,
                )
            
            return NotificationResult(
                success=True,
                channel="telegram",
                recipient=recipient,
                message_id=str(sent_message.message_id),
            )
            
        except TelegramError as e:
            logger.error(f"Telegram error sending to {recipient}: {e}")
            return NotificationResult(
                success=False,
                channel="telegram",
                recipient=recipient,
                error=str(e),
            )
        except Exception as e:
            logger.error(f"Error sending Telegram notification: {e}")
            return NotificationResult(
                success=False,
                channel="telegram",
                recipient=recipient,
                error=str(e),
            )
    
    async def send_batch(
        self,
        notifications: List[Notification],
        recipients: List[str],
    ) -> List[NotificationResult]:
        """Send notifications to multiple recipients."""
        results = []
        
        for notification, recipient in zip(notifications, recipients):
            result = await self.send(notification, recipient)
            results.append(result)
            
            # Rate limiting - delay between messages
            await asyncio.sleep(0.1)
        
        return results
    
    def _format_telegram_message(self, notification: Notification) -> str:
        """Format notification for Telegram."""
        emoji = self.get_priority_emoji(notification.priority)
        
        lines = [
            f"{emoji} *{self._escape_markdown(notification.title)}*",
            "",
            self._escape_markdown(notification.message),
        ]
        
        # Add metadata if present
        if notification.metadata:
            lines.append("")
            for key, value in notification.metadata.items():
                if value is not None:
                    lines.append(f"• *{key}:* {self._escape_markdown(str(value))}")
        
        return "\n".join(lines)
    
    def _escape_markdown(self, text: str) -> str:
        """Escape Markdown special characters."""
        special_chars = ["_", "*", "[", "]", "(", ")", "~", "`", ">", "#", "+", "-", "=", "|", "{", "}", ".", "!"]
        for char in special_chars:
            text = text.replace(char, f"\\{char}")
        return text
    
    async def send_price_alert(
        self,
        recipient: str,
        product_name: str,
        current_price: float,
        previous_price: float,
        change_percentage: float,
        url: str,
        currency: str = "USD",
    ) -> NotificationResult:
        """Send formatted price alert."""
        currency_symbols = {"USD": "$", "EUR": "€", "GBP": "£", "TRY": "₺"}
        symbol = currency_symbols.get(currency, currency)
        
        if change_percentage < 0:
            emoji = "🔔"
            title = "PRICE DROP ALERT!"
            direction = "↓"
        else:
            emoji = "📈"
            title = "Price Increase Alert"
            direction = "↑"
        
        message = f"""
{emoji} *{title}*

📦 *Product:* {product_name}

💰 *Was:* {symbol}{previous_price:,.2f}
💰 *Now:* {symbol}{current_price:,.2f}

📊 *Change:* {change_percentage:+.1f}% {direction}
"""
        
        if change_percentage < 0:
            savings = previous_price - current_price
            message += f"\n💵 *Savings:* {symbol}{savings:,.2f}"
        
        notification = Notification(
            title=title,
            message=message.strip(),
            priority=NotificationPriority.HIGH if abs(change_percentage) > 20 else NotificationPriority.NORMAL,
            url=url,
            metadata={
                "product": product_name,
                "current_price": current_price,
                "previous_price": previous_price,
                "change": change_percentage,
            },
        )
        
        return await self.send(notification, recipient)
    
    async def send_job_alert(
        self,
        recipient: str,
        title: str,
        company: str,
        location: str,
        salary: Optional[str],
        url: str,
        remote: bool = False,
    ) -> NotificationResult:
        """Send formatted job alert."""
        message = f"""
💼 *NEW JOB MATCH!*

📌 *Title:* {title}
🏢 *Company:* {company}
📍 *Location:* {location}{"🏠 Remote" if remote else ""}
"""
        
        if salary:
            message += f"\n💰 *Salary:* {salary}"
        
        notification = Notification(
            title="New Job Match!",
            message=message.strip(),
            priority=NotificationPriority.NORMAL,
            url=url,
            metadata={
                "job_title": title,
                "company": company,
                "location": location,
                "remote": remote,
            },
        )
        
        return await self.send(notification, recipient)
    
    async def send_news_alert(
        self,
        recipient: str,
        headline: str,
        source: str,
        summary: str,
        url: str,
        sentiment: Optional[str] = None,
    ) -> NotificationResult:
        """Send formatted news alert."""
        sentiment_emoji = {
            "positive": "📈",
            "negative": "📉",
            "neutral": "➡️",
        }
        
        emoji = sentiment_emoji.get(sentiment, "📰")
        
        message = f"""
{emoji} *NEWS ALERT*

📰 *{headline}*

📌 *Source:* {source}

{summary[:300]}{'...' if len(summary) > 300 else ''}
"""
        
        notification = Notification(
            title="News Alert",
            message=message.strip(),
            priority=NotificationPriority.NORMAL,
            url=url,
            metadata={
                "headline": headline,
                "source": source,
                "sentiment": sentiment,
            },
        )
        
        return await self.send(notification, recipient)
    
    async def is_available(self) -> bool:
        """Check if Telegram is available."""
        if not self.bot_token:
            return False
        
        try:
            await self.bot.get_me()
            return True
        except Exception:
            return False
