"""
AutoFlow Bot - Command Handlers
Telegram bot command implementations
"""

from datetime import datetime
from typing import Optional

from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config.settings import settings
from database.session import get_session
from database import crud
from database.models import MonitorType, MonitorStatus, UserRole
from utils.logger import logger
from bot.keyboards import (
    main_menu_keyboard,
    monitor_type_keyboard,
    admin_panel_keyboard,
    build_monitor_list_keyboard,
)


# Conversation states
(
    AWAITING_URL,
    AWAITING_NAME,
    AWAITING_KEYWORDS,
    AWAITING_THRESHOLD,
    AWAITING_BROADCAST_MESSAGE,
) = range(5)


async def send_telegram_notification(telegram_id: int, message: str, url: Optional[str] = None) -> None:
    """Send a notification to a Telegram user."""
    from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
    
    try:
        bot = Bot(token=settings.telegram_bot_token)
        
        reply_markup = None
        if url:
            reply_markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("🔗 View Product", url=url)]
            ])
        
        await bot.send_message(
            chat_id=telegram_id,
            text=message,
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )
        logger.info(f"Notification sent to {telegram_id}")
    except Exception as e:
        logger.error(f"Failed to send notification to {telegram_id}: {e}")


async def _perform_monitor_check(
    monitor_id: int,
    monitor_type: MonitorType,
    monitor_url: Optional[str],
    monitor_config: dict,
    telegram_id: Optional[int] = None,
    old_value: Optional[str] = None,
) -> Optional[str]:
    """Perform an immediate check on a monitor and return the result."""
    import httpx
    from bs4 import BeautifulSoup
    import re
    
    result = None
    
    async with get_session() as session:
        try:
            if monitor_type == MonitorType.PRICE and monitor_url:
                url_lower = monitor_url.lower()
                
                if "amazon" in url_lower:
                    # Use Playwright for Amazon
                    from scrapers import EcommerceScraper
                    scraper = EcommerceScraper(use_playwright=True)
                    scraped_data = await scraper.scrape(monitor_url)
                    
                    if scraped_data.success:
                        price = scraped_data.data.get("price")
                        currency = scraped_data.data.get("currency", "USD")
                        if price:
                            currency_symbols = {"USD": "$", "EUR": "€", "GBP": "£", "TRY": "₺"}
                            symbol = currency_symbols.get(currency, currency)
                            if currency == "TRY":
                                result = f"{price:,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")
                            else:
                                result = f"{symbol}{price:,.2f}"
                            
                            await crud.update_monitor(
                                session, monitor_id,
                                last_value=result,
                                last_checked_at=datetime.utcnow(),
                            )
                else:
                    # Use simple HTTP for other sites
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                        "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
                    }
                    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                        response = await client.get(monitor_url, headers=headers)
                        soup = BeautifulSoup(response.text, "html.parser")
                        
                        # Try common price selectors
                        price_selectors = [
                            "[itemprop='price']", ".price", ".product-price",
                            ".current-price", ".sale-price",
                        ]
                        for sel in price_selectors:
                            elem = soup.select_one(sel)
                            if elem:
                                price_text = elem.get_text(strip=True)
                                match = re.search(r'[\$€£₺]?([\d,]+\.?\d*)', price_text)
                                if match:
                                    result = f"${match.group(1)}"
                                    await crud.update_monitor(
                                        session, monitor_id,
                                        last_value=result,
                                        last_checked_at=datetime.utcnow(),
                                    )
                                    break
            
            elif monitor_type == MonitorType.STOCK:
                from scrapers import StockScraper
                symbol = monitor_config.get("symbol", "")
                if symbol:
                    scraper = StockScraper()
                    scraped_data = await scraper.scrape(symbol, monitor_type="stock")
                    if scraped_data.success:
                        result = scraped_data.data.get("display_value")
                        await crud.update_monitor(
                            session, monitor_id,
                            last_value=result,
                            last_checked_at=datetime.utcnow(),
                        )
            
            elif monitor_type == MonitorType.NEWS:
                from scrapers import NewsScraper
                keywords = monitor_config.get("keywords", [])
                scraper = NewsScraper()
                feed_url = "https://www.reddit.com/r/technology/.rss"
                scraped_data = await scraper.scrape_rss(feed_url, keywords=keywords, max_items=5)
                if scraped_data.success:
                    articles = scraped_data.data.get("articles", [])
                    if articles:
                        result = f"{len(articles)} articles found"
                        await crud.update_monitor(
                            session, monitor_id,
                            last_value=result,
                            last_checked_at=datetime.utcnow(),
                        )
        
        except Exception as e:
            logger.error(f"Monitor check error: {e}")
            await crud.update_monitor(
                session, monitor_id,
                last_error=str(e),
                last_checked_at=datetime.utcnow(),
            )
    
    # Send notification if there's a change and we have the telegram_id
    if result and telegram_id and old_value and result != old_value:
        try:
            # Parse prices for comparison
            import re
            old_num = re.sub(r'[^\d.]', '', old_value.replace(',', ''))
            new_num = re.sub(r'[^\d.]', '', result.replace(',', ''))
            
            if old_num and new_num:
                old_price = float(old_num)
                new_price = float(new_num)
                
                if old_price != new_price:
                    change_pct = ((new_price - old_price) / old_price) * 100
                    
                    if change_pct < 0:
                        emoji = "🔔📉"
                        title = "FİYAT DÜŞTÜ!"
                    else:
                        emoji = "📈"
                        title = "Fiyat Değişti"
                    
                    message = f"""
{emoji} *{title}*

💰 *Eski Fiyat:* {old_value}
💰 *Yeni Fiyat:* {result}

📊 *Değişim:* {change_pct:+.1f}%
"""
                    await send_telegram_notification(telegram_id, message, monitor_url)
        except Exception as e:
            logger.error(f"Failed to send change notification: {e}")
    
    return result


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command - register user and show main menu."""
    user = update.effective_user
    
    # Register or update user in database
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        
        if not db_user:
            db_user = await crud.create_user(
                session,
                telegram_id=user.id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name,
            )
            logger.info(f"New user registered: {user.id} (@{user.username})")
        else:
            # Update user info
            await crud.update_user(
                session,
                db_user.id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name,
                last_active_at=datetime.utcnow(),
            )
    
    welcome_text = f"""
🤖 *Welcome to AutoFlow Bot, {user.first_name}!*

I'm your intelligent automation assistant that monitors the web for you.

*What I can do:*
💰 Track product prices and alert on drops
💼 Find new job postings matching your criteria
📰 Monitor news and trending topics
📈 Track stock/crypto price movements
🌐 Detect website content changes

Get started by adding your first monitor!
    """
    
    await update.message.reply_text(
        welcome_text.strip(),
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command - show help information."""
    help_text = """
❓ *AutoFlow Bot Help*

*Commands:*
/start - Start the bot and see main menu
/help - Show this help message
/add\\_monitor - Add a new monitor
/monitors - View your monitors
/stats - View your statistics
/settings - Configure preferences
/subscribe - Enable notifications
/unsubscribe - Disable notifications
/report - Generate a report

*Admin Commands:*
/admin - Admin panel (admins only)
/broadcast - Send message to all users
/users - View user statistics

*How to Add a Monitor:*
1. Tap "Add Monitor" or use /add\\_monitor
2. Select the monitor type
3. Provide the required information
4. That's it! You'll receive alerts automatically

*Tips:*
• You can have up to {max_monitors} active monitors
• Monitors check every {check_interval} minutes by default
• Use /stats to see your alert history

Need more help? Contact @support
    """.format(
        max_monitors=settings.max_monitors_per_user,
        check_interval=settings.default_check_interval,
    )
    
    await update.message.reply_text(
        help_text.strip(),
        parse_mode="Markdown",
    )


async def add_monitor_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /add_monitor command - start monitor creation flow."""
    await update.message.reply_text(
        "➕ *Add New Monitor*\n\nWhat would you like to monitor?",
        parse_mode="Markdown",
        reply_markup=monitor_type_keyboard(),
    )


async def monitors_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /monitors command - list user's monitors."""
    user = update.effective_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if not db_user:
            await update.message.reply_text(
                "⚠️ Please use /start first to register.",
            )
            return
        
        monitors = await crud.get_user_monitors(session, db_user.id)
    
    if not monitors:
        await update.message.reply_text(
            "📊 *Your Monitors*\n\n"
            "You don't have any monitors yet.\n"
            "Use /add\\_monitor to create one!",
            parse_mode="Markdown",
        )
        return
    
    # Convert to dict for keyboard builder
    monitor_list = [
        {
            "id": m.id,
            "name": m.name,
            "type": m.type,
            "status": m.status,
        }
        for m in monitors
    ]
    
    await update.message.reply_text(
        f"📊 *Your Monitors* ({len(monitors)} total)\n\nTap a monitor to view details:",
        parse_mode="Markdown",
        reply_markup=build_monitor_list_keyboard(monitor_list),
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /stats command - show user statistics."""
    user = update.effective_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if not db_user:
            await update.message.reply_text(
                "⚠️ Please use /start first to register.",
            )
            return
        
        monitors = await crud.get_user_monitors(session, db_user.id)
        notifications = await crud.get_user_notifications(session, db_user.id, limit=100)
        
        # Count by status
        active_count = sum(1 for m in monitors if m.status == MonitorStatus.ACTIVE)
        paused_count = sum(1 for m in monitors if m.status == MonitorStatus.PAUSED)
        
        # Count notifications by channel
        telegram_count = sum(1 for n in notifications if n.channel == "telegram")
        discord_count = sum(1 for n in notifications if n.channel == "discord")
        email_count = sum(1 for n in notifications if n.channel == "email")
    
    stats_text = f"""
📈 *Your Statistics*

*Account:*
👤 User: @{user.username or 'N/A'}
📅 Member Since: {db_user.created_at.strftime('%Y-%m-%d')}
🕐 Last Active: {db_user.last_active_at.strftime('%Y-%m-%d %H:%M') if db_user.last_active_at else 'N/A'}

*Monitors:*
📊 Total: {len(monitors)}
✅ Active: {active_count}
⏸ Paused: {paused_count}

*Notifications Received:*
📱 Telegram: {telegram_count}
💬 Discord: {discord_count}
📧 Email: {email_count}
📊 Total: {len(notifications)}
    """
    
    await update.message.reply_text(
        stats_text.strip(),
        parse_mode="Markdown",
    )


async def subscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /subscribe command - enable notifications."""
    user = update.effective_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if not db_user:
            await update.message.reply_text(
                "⚠️ Please use /start first to register.",
            )
            return
        
        await crud.update_user(session, db_user.id, is_subscribed=True)
    
    await update.message.reply_text(
        "🔔 *Notifications Enabled!*\n\n"
        "You will now receive alerts for your monitors.\n"
        "Use /unsubscribe to disable.",
        parse_mode="Markdown",
    )


async def unsubscribe_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /unsubscribe command - disable notifications."""
    user = update.effective_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if not db_user:
            await update.message.reply_text(
                "⚠️ Please use /start first to register.",
            )
            return
        
        await crud.update_user(session, db_user.id, is_subscribed=False)
    
    await update.message.reply_text(
        "🔕 *Notifications Disabled*\n\n"
        "You will no longer receive alerts.\n"
        "Use /subscribe to re-enable.",
        parse_mode="Markdown",
    )


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /settings command - show settings menu."""
    from bot.keyboards import settings_keyboard
    
    await update.message.reply_text(
        "⚙️ *Settings*\n\nConfigure your preferences:",
        parse_mode="Markdown",
        reply_markup=settings_keyboard(),
    )


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /report command - generate status report."""
    user = update.effective_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if not db_user:
            await update.message.reply_text(
                "⚠️ Please use /start first to register.",
            )
            return
        
        monitors = await crud.get_user_monitors(session, db_user.id)
    
    if not monitors:
        await update.message.reply_text(
            "📋 *Status Report*\n\n"
            "No monitors configured.\n"
            "Use /add\\_monitor to get started!",
            parse_mode="Markdown",
        )
        return
    
    report_lines = ["📋 *Status Report*\n", f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}\n"]
    
    for monitor in monitors:
        status_emoji = "✅" if monitor.status == "active" else "⏸"
        type_emoji = {
            "price": "💰",
            "job": "💼",
            "news": "📰",
            "stock": "📈",
            "website": "🌐",
        }.get(monitor.type, "📊")
        
        last_check = monitor.last_checked_at.strftime('%Y-%m-%d %H:%M') if monitor.last_checked_at else "Never"
        
        report_lines.append(
            f"\n{status_emoji} {type_emoji} *{monitor.name}*\n"
            f"   Status: {monitor.status.title()}\n"
            f"   Last Check: {last_check}\n"
        )
    
    await update.message.reply_text(
        "".join(report_lines),
        parse_mode="Markdown",
    )


# Admin commands

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /admin command - show admin panel."""
    user = update.effective_user
    
    if user.id not in settings.admin_ids:
        await update.message.reply_text(
            "⛔ You don't have permission to access this command.",
        )
        return
    
    await update.message.reply_text(
        "👑 *Admin Panel*\n\nSelect an option:",
        parse_mode="Markdown",
        reply_markup=admin_panel_keyboard(),
    )


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /broadcast command - send message to all users."""
    user = update.effective_user
    
    if user.id not in settings.admin_ids:
        await update.message.reply_text(
            "⛔ You don't have permission to access this command.",
        )
        return ConversationHandler.END
    
    await update.message.reply_text(
        "📢 *Broadcast Message*\n\n"
        "Send the message you want to broadcast to all users.\n"
        "Use /cancel to abort.",
        parse_mode="Markdown",
    )
    
    return AWAITING_BROADCAST_MESSAGE


async def broadcast_message_received(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle broadcast message content."""
    message = update.message.text
    
    async with get_session() as session:
        users = await crud.get_all_users(session)
        
        sent_count = 0
        failed_count = 0
        
        for db_user in users:
            if not db_user.telegram_id:
                continue
            
            try:
                await context.bot.send_message(
                    chat_id=db_user.telegram_id,
                    text=f"📢 *Broadcast Message*\n\n{message}",
                    parse_mode="Markdown",
                )
                sent_count += 1
            except Exception as e:
                logger.error(f"Failed to send broadcast to {db_user.telegram_id}: {e}")
                failed_count += 1
    
    await update.message.reply_text(
        f"📊 *Broadcast Complete*\n\n"
        f"✅ Sent: {sent_count}\n"
        f"❌ Failed: {failed_count}",
        parse_mode="Markdown",
    )
    
    return ConversationHandler.END


async def users_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /users command - show user statistics."""
    user = update.effective_user
    
    if user.id not in settings.admin_ids:
        await update.message.reply_text(
            "⛔ You don't have permission to access this command.",
        )
        return
    
    async with get_session() as session:
        users = await crud.get_all_users(session)
        
        total_users = len(users)
        active_today = sum(
            1 for u in users
            if u.last_active_at and (datetime.utcnow() - u.last_active_at).days == 0
        )
        active_week = sum(
            1 for u in users
            if u.last_active_at and (datetime.utcnow() - u.last_active_at).days <= 7
        )
        admins = sum(1 for u in users if u.role == UserRole.ADMIN)
    
    await update.message.reply_text(
        f"👥 *User Statistics*\n\n"
        f"📊 Total Users: {total_users}\n"
        f"🟢 Active Today: {active_today}\n"
        f"📅 Active This Week: {active_week}\n"
        f"👑 Admins: {admins}",
        parse_mode="Markdown",
    )


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /cancel command - cancel current operation."""
    context.user_data.clear()
    
    await update.message.reply_text(
        "❌ Operation cancelled.\n\nUse /start to return to the main menu.",
    )
    
    return ConversationHandler.END


# Monitor creation conversation handlers

async def add_monitor_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Start monitor creation conversation."""
    await update.message.reply_text(
        "➕ *Add New Monitor*\n\nWhat would you like to monitor?",
        parse_mode="Markdown",
        reply_markup=monitor_type_keyboard(),
    )
    return ConversationHandler.END


async def handle_url_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle URL input for monitor creation."""
    url = update.message.text.strip()
    
    # Basic URL validation
    if not url.startswith(("http://", "https://")):
        await update.message.reply_text(
            "⚠️ Please provide a valid URL starting with http:// or https://",
        )
        return AWAITING_URL
    
    context.user_data["monitor_url"] = url
    
    await update.message.reply_text(
        "📝 Great! Now give your monitor a name:",
    )
    
    return AWAITING_NAME


async def handle_name_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle name input for monitor creation."""
    name = update.message.text.strip()[:100]  # Limit length
    
    context.user_data["monitor_name"] = name
    user = update.effective_user
    
    # Create the monitor
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        
        if not db_user:
            await update.message.reply_text(
                "⚠️ Please use /start first to register.",
            )
            return ConversationHandler.END
        
        monitor_type = context.user_data.get("monitor_type", MonitorType.PRICE)
        
        monitor = await crud.create_monitor(
            session,
            user_id=db_user.id,
            name=name,
            type=monitor_type,
            url=context.user_data.get("monitor_url"),
            config=context.user_data.get("monitor_config", {}),
        )
    
    await update.message.reply_text(
        f"✅ *Monitor Created!*\n\n"
        f"Name: {name}\n"
        f"Type: {monitor_type.value}\n\n"
        f"I'll start monitoring and notify you of any changes!",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )
    
    context.user_data.clear()
    return ConversationHandler.END


async def handle_keywords_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle keywords input for monitor creation."""
    keywords = [k.strip() for k in update.message.text.split(",")]
    
    context.user_data["monitor_config"] = {"keywords": keywords}
    
    await update.message.reply_text(
        "📝 Great! Now give your monitor a name:",
    )
    
    return AWAITING_NAME


# Message handler for various inputs
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle general messages based on context."""
    awaiting = context.user_data.get("awaiting")
    
    if awaiting == "product_url":
        context.user_data["monitor_url"] = update.message.text.strip()
        context.user_data["monitor_type"] = MonitorType.PRICE
        context.user_data["awaiting"] = None
        
        await update.message.reply_text(
            "📝 Great! Now give your price monitor a name:",
        )
        context.user_data["awaiting"] = "monitor_name"
    
    elif awaiting == "job_keywords":
        keywords = [k.strip() for k in update.message.text.split(",")]
        context.user_data["monitor_config"] = {"keywords": keywords}
        context.user_data["monitor_type"] = MonitorType.JOB
        context.user_data["awaiting"] = None
        
        await update.message.reply_text(
            "📝 Great! Now give your job alert a name:",
        )
        context.user_data["awaiting"] = "monitor_name"
    
    elif awaiting == "news_keywords":
        keywords = [k.strip() for k in update.message.text.split(",")]
        context.user_data["monitor_config"] = {"keywords": keywords}
        context.user_data["monitor_type"] = MonitorType.NEWS
        context.user_data["awaiting"] = None
        
        await update.message.reply_text(
            "📝 Great! Now give your news tracker a name:",
        )
        context.user_data["awaiting"] = "monitor_name"
    
    elif awaiting == "stock_symbol":
        symbol = update.message.text.strip().upper()
        context.user_data["monitor_config"] = {"symbol": symbol}
        context.user_data["monitor_type"] = MonitorType.STOCK
        context.user_data["awaiting"] = None
        
        await update.message.reply_text(
            f"📝 Tracking {symbol}. Now give your monitor a name:",
        )
        context.user_data["awaiting"] = "monitor_name"
    
    elif awaiting == "website_url":
        context.user_data["monitor_url"] = update.message.text.strip()
        context.user_data["monitor_type"] = MonitorType.WEBSITE
        context.user_data["awaiting"] = None
        
        await update.message.reply_text(
            "📝 Great! Now give your website monitor a name:",
        )
        context.user_data["awaiting"] = "monitor_name"
    
    elif awaiting == "monitor_name":
        name = update.message.text.strip()[:100]
        user = update.effective_user
        
        async with get_session() as session:
            db_user = await crud.get_user_by_telegram_id(session, user.id)
            
            if not db_user:
                await update.message.reply_text(
                    "⚠️ Please use /start first to register.",
                )
                context.user_data.clear()
                return
            
            monitor_type = context.user_data.get("monitor_type", MonitorType.PRICE)
            
            monitor = await crud.create_monitor(
                session,
                user_id=db_user.id,
                name=name,
                type=monitor_type,
                url=context.user_data.get("monitor_url"),
                config=context.user_data.get("monitor_config", {}),
            )
            monitor_id = monitor.id
            monitor_url = monitor.url
            monitor_config = monitor.config
        
        type_emoji = {
            MonitorType.PRICE: "💰",
            MonitorType.JOB: "💼",
            MonitorType.NEWS: "📰",
            MonitorType.STOCK: "📈",
            MonitorType.WEBSITE: "🌐",
        }.get(monitor_type, "📊")
        
        await update.message.reply_text(
            f"✅ *Monitor Created!*\n\n"
            f"{type_emoji} Name: {name}\n"
            f"Type: {monitor_type.value}\n\n"
            f"🔄 Running initial check...",
            parse_mode="Markdown",
        )
        
        # Perform initial check immediately
        try:
            initial_result = await _perform_monitor_check(
                monitor_id, monitor_type, monitor_url, monitor_config
            )
            if initial_result:
                await update.message.reply_text(
                    f"✅ *Initial Check Complete!*\n\n"
                    f"📊 Result: {initial_result}\n\n"
                    f"I'll continue monitoring and notify you of changes!",
                    parse_mode="Markdown",
                    reply_markup=main_menu_keyboard(),
                )
            else:
                await update.message.reply_text(
                    f"⚠️ Initial check didn't return data yet.\n"
                    f"I'll keep trying and notify you when data is available!",
                    reply_markup=main_menu_keyboard(),
                )
        except Exception as e:
            logger.error(f"Initial check failed: {e}")
            await update.message.reply_text(
                f"⚠️ Initial check encountered an issue, but monitoring is active.\n"
                f"I'll retry automatically!",
                reply_markup=main_menu_keyboard(),
            )
        
        context.user_data.clear()
    
    else:
        # No specific context, show help
        await update.message.reply_text(
            "I'm not sure what you mean. Use /help for available commands.",
            reply_markup=main_menu_keyboard(),
        )


def get_broadcast_handler() -> ConversationHandler:
    """Create broadcast conversation handler."""
    return ConversationHandler(
        entry_points=[CommandHandler("broadcast", broadcast_command)],
        states={
            AWAITING_BROADCAST_MESSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, broadcast_message_received),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_command)],
    )
