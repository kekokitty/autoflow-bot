"""
AutoFlow Bot - Email Notifier
Send notifications via email (SMTP/SendGrid)
"""

import asyncio
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional

import aiosmtplib
from jinja2 import Template
from loguru import logger

from config.settings import settings
from notifications.base_notifier import (
    BaseNotifier,
    Notification,
    NotificationPriority,
    NotificationResult,
)


class EmailNotifier(BaseNotifier):
    """Email notification channel."""
    
    # HTML email template
    EMAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background-color: #f4f4f4;
            margin: 0;
            padding: 0;
        }
        .container {
            max-width: 600px;
            margin: 20px auto;
            background: #ffffff;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        .header h1 {
            margin: 0;
            font-size: 24px;
            font-weight: 600;
        }
        .priority-badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
            margin-top: 10px;
        }
        .priority-low { background: #808080; }
        .priority-normal { background: #5865F2; }
        .priority-high { background: #FFA500; }
        .priority-critical { background: #FF0000; }
        .content {
            padding: 30px;
        }
        .message {
            font-size: 16px;
            color: #444;
            margin-bottom: 20px;
        }
        .metadata {
            background: #f8f9fa;
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
        }
        .metadata-item {
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid #eee;
        }
        .metadata-item:last-child {
            border-bottom: none;
        }
        .metadata-label {
            font-weight: 600;
            color: #666;
        }
        .metadata-value {
            color: #333;
        }
        .cta-button {
            display: inline-block;
            padding: 14px 28px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white !important;
            text-decoration: none;
            border-radius: 6px;
            font-weight: 600;
            margin: 20px 0;
        }
        .footer {
            background: #f8f9fa;
            padding: 20px;
            text-align: center;
            font-size: 12px;
            color: #666;
        }
        .price-comparison {
            display: flex;
            justify-content: space-around;
            text-align: center;
            margin: 20px 0;
        }
        .price-box {
            padding: 15px;
            background: #f8f9fa;
            border-radius: 8px;
        }
        .price-label {
            font-size: 12px;
            color: #666;
            margin-bottom: 5px;
        }
        .price-value {
            font-size: 24px;
            font-weight: 700;
        }
        .price-old {
            color: #999;
            text-decoration: line-through;
        }
        .price-new {
            color: #00aa00;
        }
        .change-positive { color: #00aa00; }
        .change-negative { color: #ff0000; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{{ title }}</h1>
            <span class="priority-badge priority-{{ priority }}">{{ priority | upper }}</span>
        </div>
        <div class="content">
            <div class="message">{{ message | safe }}</div>
            
            {% if metadata %}
            <div class="metadata">
                {% for key, value in metadata.items() %}
                {% if value is not none %}
                <div class="metadata-item">
                    <span class="metadata-label">{{ key | replace('_', ' ') | title }}</span>
                    <span class="metadata-value">{{ value }}</span>
                </div>
                {% endif %}
                {% endfor %}
            </div>
            {% endif %}
            
            {% if url %}
            <div style="text-align: center;">
                <a href="{{ url }}" class="cta-button">View Details →</a>
            </div>
            {% endif %}
        </div>
        <div class="footer">
            <p>This email was sent by AutoFlow Bot</p>
            <p>You're receiving this because you subscribed to notifications.</p>
        </div>
    </div>
</body>
</html>
"""
    
    def __init__(
        self,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        smtp_user: Optional[str] = None,
        smtp_password: Optional[str] = None,
        from_email: Optional[str] = None,
        from_name: Optional[str] = None,
        use_tls: bool = True,
    ):
        super().__init__("email")
        self.smtp_host = smtp_host or settings.smtp_host
        self.smtp_port = smtp_port or settings.smtp_port
        self.smtp_user = smtp_user or settings.smtp_user
        self.smtp_password = smtp_password or settings.smtp_password
        self.from_email = from_email or settings.smtp_from_email
        self.from_name = from_name or settings.smtp_from_name
        self.use_tls = use_tls
        
        self.enabled = bool(self.smtp_user and self.smtp_password)
        self.template = Template(self.EMAIL_TEMPLATE)
    
    async def send(
        self,
        notification: Notification,
        recipient: str,
    ) -> NotificationResult:
        """Send email notification."""
        if not self.enabled:
            return NotificationResult(
                success=False,
                channel="email",
                recipient=recipient,
                error="Email not configured",
            )
        
        try:
            # Create message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = notification.title
            msg["From"] = f"{self.from_name} <{self.from_email}>"
            msg["To"] = recipient
            
            # Add priority header
            if notification.priority == NotificationPriority.CRITICAL:
                msg["X-Priority"] = "1"
                msg["Importance"] = "high"
            elif notification.priority == NotificationPriority.HIGH:
                msg["X-Priority"] = "2"
            
            # Plain text version
            plain_text = self._format_plain_text(notification)
            msg.attach(MIMEText(plain_text, "plain"))
            
            # HTML version
            html_content = self._render_html(notification)
            msg.attach(MIMEText(html_content, "html"))
            
            # Send email
            await aiosmtplib.send(
                msg,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.smtp_user,
                password=self.smtp_password,
                start_tls=self.use_tls,
            )
            
            logger.info(f"Email sent to {recipient}")
            
            return NotificationResult(
                success=True,
                channel="email",
                recipient=recipient,
            )
            
        except aiosmtplib.SMTPException as e:
            logger.error(f"SMTP error sending to {recipient}: {e}")
            return NotificationResult(
                success=False,
                channel="email",
                recipient=recipient,
                error=str(e),
            )
        except Exception as e:
            logger.error(f"Error sending email: {e}")
            return NotificationResult(
                success=False,
                channel="email",
                recipient=recipient,
                error=str(e),
            )
    
    async def send_batch(
        self,
        notifications: List[Notification],
        recipients: List[str],
    ) -> List[NotificationResult]:
        """Send emails to multiple recipients."""
        results = []
        
        for notification, recipient in zip(notifications, recipients):
            result = await self.send(notification, recipient)
            results.append(result)
            
            # Rate limiting
            await asyncio.sleep(0.2)
        
        return results
    
    def _format_plain_text(self, notification: Notification) -> str:
        """Format notification as plain text."""
        lines = [
            notification.title,
            "=" * len(notification.title),
            "",
            notification.message,
            "",
        ]
        
        if notification.metadata:
            lines.append("Details:")
            for key, value in notification.metadata.items():
                if value is not None:
                    lines.append(f"  - {key}: {value}")
            lines.append("")
        
        if notification.url:
            lines.extend(["", f"Link: {notification.url}"])
        
        lines.extend([
            "",
            "---",
            "AutoFlow Bot - Automated Monitoring System",
        ])
        
        return "\n".join(lines)
    
    def _render_html(self, notification: Notification) -> str:
        """Render HTML email from template."""
        return self.template.render(
            title=notification.title,
            message=notification.message.replace("\n", "<br>"),
            priority=notification.priority.value,
            metadata=notification.metadata,
            url=notification.url,
        )
    
    async def send_price_alert_email(
        self,
        recipient: str,
        product_name: str,
        current_price: float,
        previous_price: float,
        change_percentage: float,
        url: str,
        currency: str = "USD",
        image_url: Optional[str] = None,
    ) -> NotificationResult:
        """Send formatted price alert email."""
        currency_symbols = {"USD": "$", "EUR": "€", "GBP": "£", "TRY": "₺"}
        symbol = currency_symbols.get(currency, currency)
        
        if change_percentage < 0:
            title = f"🔔 Price Drop Alert: {product_name}"
            savings = previous_price - current_price
            change_class = "change-positive"
        else:
            title = f"📈 Price Increase: {product_name}"
            savings = 0
            change_class = "change-negative"
        
        # Custom HTML for price comparison
        message = f"""
        <h2 style="margin: 0 0 20px 0;">{product_name}</h2>
        <div class="price-comparison">
            <div class="price-box">
                <div class="price-label">Was</div>
                <div class="price-value price-old">{symbol}{previous_price:,.2f}</div>
            </div>
            <div class="price-box">
                <div class="price-label">Now</div>
                <div class="price-value price-new">{symbol}{current_price:,.2f}</div>
            </div>
        </div>
        <p style="text-align: center; font-size: 18px;">
            Change: <span class="{change_class}">{change_percentage:+.1f}%</span>
        </p>
        """
        
        if savings > 0:
            message += f"""
            <p style="text-align: center; font-size: 20px; color: #00aa00; font-weight: bold;">
                You Save: {symbol}{savings:,.2f}
            </p>
            """
        
        notification = Notification(
            title=title,
            message=message,
            priority=NotificationPriority.HIGH if abs(change_percentage) > 20 else NotificationPriority.NORMAL,
            url=url,
            image_url=image_url,
        )
        
        return await self.send(notification, recipient)
    
    async def send_digest_email(
        self,
        recipient: str,
        subject: str,
        items: List[dict],
        intro_text: str = "",
    ) -> NotificationResult:
        """Send digest email with multiple items."""
        items_html = ""
        for item in items:
            items_html += f"""
            <div style="padding: 15px; margin: 10px 0; background: #f8f9fa; border-radius: 8px;">
                <h3 style="margin: 0 0 10px 0;">{item.get('title', '')}</h3>
                <p style="margin: 0; color: #666;">{item.get('description', '')}</p>
                {f'<a href="{item["url"]}" style="color: #667eea;">View →</a>' if item.get('url') else ''}
            </div>
            """
        
        message = f"""
        <p>{intro_text}</p>
        <div style="margin: 20px 0;">
            {items_html}
        </div>
        """
        
        notification = Notification(
            title=subject,
            message=message,
            priority=NotificationPriority.NORMAL,
        )
        
        return await self.send(notification, recipient)
    
    async def is_available(self) -> bool:
        """Check if email is available."""
        if not self.enabled:
            return False
        
        try:
            async with aiosmtplib.SMTP(
                hostname=self.smtp_host,
                port=self.smtp_port,
                start_tls=self.use_tls,
                timeout=5,
            ) as smtp:
                await smtp.login(self.smtp_user, self.smtp_password)
            return True
        except Exception:
            return False
