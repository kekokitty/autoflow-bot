"""
AutoFlow Bot - Inline Keyboards
Telegram inline keyboard definitions and handlers
"""

from enum import Enum
from typing import List, Optional
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from loguru import logger

from config.settings import settings
from database.session import get_session
from database import crud
import httpx
from bs4 import BeautifulSoup
import re


async def safe_edit_message(query, text: str, **kwargs) -> bool:
    """Safely edit message, handling 'Message is not modified' errors."""
    try:
        await query.edit_message_text(text, **kwargs)
        return True
    except Exception as e:
        if "Message is not modified" in str(e):
            # Message is the same, just acknowledge silently
            try:
                await query.answer("✅")
            except Exception:
                pass
            return False
        else:
            logger.error(f"Error editing message: {e}")
            try:
                await query.answer("⚠️ Error updating message", show_alert=False)
            except Exception:
                pass
            return False


class CallbackAction(str, Enum):
    """Callback action types."""
    # Monitor types
    MONITOR_PRICE = "monitor:price"
    MONITOR_JOB = "monitor:job"
    MONITOR_NEWS = "monitor:news"
    MONITOR_STOCK = "monitor:stock"
    MONITOR_WEBSITE = "monitor:website"
    
    # Monitor management
    MONITOR_VIEW = "monitor:view"
    MONITOR_PAUSE = "monitor:pause"
    MONITOR_RESUME = "monitor:resume"
    MONITOR_DELETE = "monitor:delete"
    MONITOR_EDIT = "monitor:edit"
    
    # Navigation
    NAV_BACK = "nav:back"
    NAV_NEXT = "nav:next"
    NAV_PREV = "nav:prev"
    NAV_HOME = "nav:home"
    
    # Confirmations
    CONFIRM_YES = "confirm:yes"
    CONFIRM_NO = "confirm:no"
    
    # Admin
    ADMIN_STATS = "admin:stats"
    ADMIN_USERS = "admin:users"
    ADMIN_MONITORS = "admin:monitors"
    ADMIN_BROADCAST = "admin:broadcast"
    
    # Sites for price monitoring
    SITE_AMAZON = "site:amazon"
    SITE_EBAY = "site:ebay"
    SITE_WALMART = "site:walmart"
    SITE_OTHER = "site:other"
    
    # Job sources
    JOB_LINKEDIN = "job:linkedin"
    JOB_INDEED = "job:indeed"
    JOB_REMOTEOK = "job:remoteok"
    JOB_RSS = "job:rss"
    
    # News sources
    NEWS_HACKERNEWS = "news:hackernews"
    NEWS_TECHCRUNCH = "news:techcrunch"
    NEWS_REDDIT = "news:reddit"
    NEWS_CUSTOM = "news:custom"
    
    # Settings
    SETTINGS_NOTIFICATIONS = "settings:notifications"
    SETTINGS_CHANNELS = "settings:channels"
    SETTINGS_FREQUENCY = "settings:frequency"


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Create main menu keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("📊 My Monitors", callback_data="menu:monitors"),
            InlineKeyboardButton("➕ Add Monitor", callback_data="menu:add"),
        ],
        [
            InlineKeyboardButton("📈 Statistics", callback_data="menu:stats"),
            InlineKeyboardButton("⚙️ Settings", callback_data="menu:settings"),
        ],
        [
            InlineKeyboardButton("❓ Help", callback_data="menu:help"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def monitor_type_keyboard() -> InlineKeyboardMarkup:
    """Create monitor type selection keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("💰 Price Tracker", callback_data=CallbackAction.MONITOR_PRICE),
            InlineKeyboardButton("💼 Job Alert", callback_data=CallbackAction.MONITOR_JOB),
        ],
        [
            InlineKeyboardButton("📰 News Tracker", callback_data=CallbackAction.MONITOR_NEWS),
            InlineKeyboardButton("📈 Stock/Crypto", callback_data=CallbackAction.MONITOR_STOCK),
        ],
        [
            InlineKeyboardButton("🌐 Website Monitor", callback_data=CallbackAction.MONITOR_WEBSITE),
        ],
        [
            InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_BACK),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def ecommerce_site_keyboard() -> InlineKeyboardMarkup:
    """Create e-commerce site selection keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("🛒 Amazon", callback_data=CallbackAction.SITE_AMAZON),
            InlineKeyboardButton("🏪 eBay", callback_data=CallbackAction.SITE_EBAY),
        ],
        [
            InlineKeyboardButton("🏬 Walmart", callback_data=CallbackAction.SITE_WALMART),
            InlineKeyboardButton("🔗 Other URL", callback_data=CallbackAction.SITE_OTHER),
        ],
        [
            InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_BACK),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def job_source_keyboard() -> InlineKeyboardMarkup:
    """Create job source selection keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("💼 LinkedIn", callback_data=CallbackAction.JOB_LINKEDIN),
            InlineKeyboardButton("🔍 Indeed", callback_data=CallbackAction.JOB_INDEED),
        ],
        [
            InlineKeyboardButton("🏠 RemoteOK", callback_data=CallbackAction.JOB_REMOTEOK),
            InlineKeyboardButton("📡 RSS Feed", callback_data=CallbackAction.JOB_RSS),
        ],
        [
            InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_BACK),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def news_source_keyboard() -> InlineKeyboardMarkup:
    """Create news source selection keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("🔶 Hacker News", callback_data=CallbackAction.NEWS_HACKERNEWS),
            InlineKeyboardButton("💚 TechCrunch", callback_data=CallbackAction.NEWS_TECHCRUNCH),
        ],
        [
            InlineKeyboardButton("🔴 Reddit", callback_data=CallbackAction.NEWS_REDDIT),
            InlineKeyboardButton("📡 Custom RSS", callback_data=CallbackAction.NEWS_CUSTOM),
        ],
        [
            InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_BACK),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def monitor_actions_keyboard(monitor_id: int, is_active: bool = True) -> InlineKeyboardMarkup:
    """Create monitor actions keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("📊 View Data", callback_data=f"{CallbackAction.MONITOR_VIEW}:{monitor_id}"),
            InlineKeyboardButton("✏️ Edit", callback_data=f"{CallbackAction.MONITOR_EDIT}:{monitor_id}"),
        ],
    ]
    
    if is_active:
        keyboard.append([
            InlineKeyboardButton("⏸ Pause", callback_data=f"{CallbackAction.MONITOR_PAUSE}:{monitor_id}"),
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("▶️ Resume", callback_data=f"{CallbackAction.MONITOR_RESUME}:{monitor_id}"),
        ])
    
    keyboard.append([
        InlineKeyboardButton("🗑 Delete", callback_data=f"{CallbackAction.MONITOR_DELETE}:{monitor_id}"),
    ])
    
    keyboard.append([
        InlineKeyboardButton("« Back to List", callback_data=CallbackAction.NAV_BACK),
    ])
    
    return InlineKeyboardMarkup(keyboard)


def confirmation_keyboard(action: str, item_id: Optional[int] = None) -> InlineKeyboardMarkup:
    """Create yes/no confirmation keyboard."""
    suffix = f":{item_id}" if item_id else ""
    keyboard = [
        [
            InlineKeyboardButton("✅ Yes", callback_data=f"{CallbackAction.CONFIRM_YES}:{action}{suffix}"),
            InlineKeyboardButton("❌ No", callback_data=f"{CallbackAction.CONFIRM_NO}:{action}{suffix}"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def pagination_keyboard(
    current_page: int,
    total_pages: int,
    callback_prefix: str,
) -> InlineKeyboardMarkup:
    """Create pagination keyboard."""
    keyboard = []
    
    nav_buttons = []
    if current_page > 1:
        nav_buttons.append(
            InlineKeyboardButton("« Prev", callback_data=f"{callback_prefix}:page:{current_page - 1}")
        )
    
    nav_buttons.append(
        InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="noop")
    )
    
    if current_page < total_pages:
        nav_buttons.append(
            InlineKeyboardButton("Next »", callback_data=f"{callback_prefix}:page:{current_page + 1}")
        )
    
    keyboard.append(nav_buttons)
    keyboard.append([InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_BACK)])
    
    return InlineKeyboardMarkup(keyboard)


def admin_panel_keyboard() -> InlineKeyboardMarkup:
    """Create admin panel keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("📊 System Stats", callback_data=CallbackAction.ADMIN_STATS),
            InlineKeyboardButton("👥 Users", callback_data=CallbackAction.ADMIN_USERS),
        ],
        [
            InlineKeyboardButton("🔍 All Monitors", callback_data=CallbackAction.ADMIN_MONITORS),
            InlineKeyboardButton("📢 Broadcast", callback_data=CallbackAction.ADMIN_BROADCAST),
        ],
        [
            InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def settings_keyboard() -> InlineKeyboardMarkup:
    """Create settings keyboard."""
    keyboard = [
        [
            InlineKeyboardButton("🔔 Notifications", callback_data=CallbackAction.SETTINGS_NOTIFICATIONS),
        ],
        [
            InlineKeyboardButton("📱 Channels", callback_data=CallbackAction.SETTINGS_CHANNELS),
        ],
        [
            InlineKeyboardButton("⏰ Frequency", callback_data=CallbackAction.SETTINGS_FREQUENCY),
        ],
        [
            InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)


def build_monitor_list_keyboard(
    monitors: List[dict],
    page: int = 1,
    per_page: int = 5,
) -> InlineKeyboardMarkup:
    """Build keyboard with monitor list."""
    keyboard = []
    
    # Calculate pagination
    start = (page - 1) * per_page
    end = start + per_page
    page_monitors = monitors[start:end]
    total_pages = (len(monitors) + per_page - 1) // per_page
    
    # Add monitor buttons
    for monitor in page_monitors:
        status_emoji = "✅" if monitor.get("status") == "active" else "⏸"
        type_emoji = {
            "price": "💰",
            "job": "💼",
            "news": "📰",
            "stock": "📈",
            "website": "🌐",
        }.get(monitor.get("type"), "📊")
        
        keyboard.append([
            InlineKeyboardButton(
                f"{status_emoji} {type_emoji} {monitor.get('name', 'Monitor')[:30]}",
                callback_data=f"{CallbackAction.MONITOR_VIEW}:{monitor['id']}",
            )
        ])
    
    # Add pagination
    if total_pages > 1:
        nav = []
        if page > 1:
            nav.append(InlineKeyboardButton("« Prev", callback_data=f"monitors:page:{page - 1}"))
        nav.append(InlineKeyboardButton(f"{page}/{total_pages}", callback_data="noop"))
        if page < total_pages:
            nav.append(InlineKeyboardButton("Next »", callback_data=f"monitors:page:{page + 1}"))
        keyboard.append(nav)
    
    # Add action buttons
    keyboard.append([
        InlineKeyboardButton("➕ Add New", callback_data="menu:add"),
        InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME),
    ])
    
    return InlineKeyboardMarkup(keyboard)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle all callback queries from inline keyboards."""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    # Handle different callback actions
    if data == "noop":
        return
    
    if data.startswith("menu:"):
        await handle_menu_callback(query, context, data)
    elif data.startswith("monitor:"):
        await handle_monitor_callback(query, context, data)
    elif data.startswith("nav:"):
        await handle_nav_callback(query, context, data)
    elif data.startswith("confirm:"):
        await handle_confirm_callback(query, context, data)
    elif data.startswith("admin:"):
        await handle_admin_callback(query, context, data)
    elif data.startswith("site:"):
        await handle_site_callback(query, context, data)
    elif data.startswith("job:"):
        await handle_job_callback(query, context, data)
    elif data.startswith("news:"):
        await handle_news_callback(query, context, data)
    elif data.startswith("settings:"):
        await handle_settings_callback(query, context, data)
    elif data.startswith("notify:"):
        await handle_notify_callback(query, context, data)
    elif data.startswith("channel:"):
        await handle_channel_callback(query, context, data)
    elif data.startswith("freq:"):
        await handle_frequency_callback(query, context, data)


async def handle_menu_callback(query, context, data: str) -> None:
    """Handle menu callbacks."""
    action = data.split(":")[1]
    
    if action == "monitors":
        # Show user's monitors from database
        user = query.from_user
        async with get_session() as session:
            db_user = await crud.get_user_by_telegram_id(session, user.id)
            if not db_user:
                await query.edit_message_text(
                    "⚠️ Please use /start first to register.",
                )
                return
            
            monitors = await crud.get_user_monitors(session, db_user.id)
        
        if not monitors:
            await query.edit_message_text(
                "📊 *Your Monitors*\n\nYou don't have any monitors yet.\nTap 'Add New' to create one!",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("➕ Add New", callback_data="menu:add")],
                    [InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME)],
                ]),
            )
        else:
            # Build monitor list
            monitor_buttons = []
            for m in monitors:
                status_icon = "✅" if m.status == "active" else "⏸️" if m.status == "paused" else "❌"
                type_icon = {"price": "💰", "job": "💼", "news": "📰", "stock": "📈", "website": "🌐"}.get(m.type, "📊")
                monitor_buttons.append([
                    InlineKeyboardButton(
                        f"{status_icon} {type_icon} {m.name}",
                        callback_data=f"monitor:view:{m.id}"
                    )
                ])
            
            monitor_buttons.append([InlineKeyboardButton("➕ Add New", callback_data="menu:add")])
            monitor_buttons.append([InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME)])
            
            await query.edit_message_text(
                f"📊 *Your Monitors* ({len(monitors)} total)\n\nTap a monitor to view details:",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(monitor_buttons),
            )
    
    elif action == "add":
        await query.edit_message_text(
            "➕ *Add New Monitor*\n\nWhat would you like to monitor?",
            parse_mode="Markdown",
            reply_markup=monitor_type_keyboard(),
        )
    
    elif action == "stats":
        await query.edit_message_text(
            "📈 *Your Statistics*\n\n"
            "📊 Active Monitors: 0\n"
            "🔔 Alerts Received: 0\n"
            "📅 Member Since: Today\n",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME)],
            ]),
        )
    
    elif action == "settings":
        await query.edit_message_text(
            "⚙️ *Settings*\n\nConfigure your preferences:",
            parse_mode="Markdown",
            reply_markup=settings_keyboard(),
        )
    
    elif action == "help":
        help_text = """
❓ *Help*

*Available Commands:*
/start - Start the bot
/help - Show this help
/add\\_monitor - Add new monitor
/stats - View your statistics
/subscribe - Enable notifications
/unsubscribe - Disable notifications

*Monitor Types:*
💰 Price Tracker - Track product prices
💼 Job Alert - Find job postings
📰 News Tracker - Follow news topics
📈 Stock/Crypto - Track investments
🌐 Website Monitor - Detect changes

Need more help? Contact @support
        """
        await query.edit_message_text(
            help_text.strip(),
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data=CallbackAction.NAV_HOME)],
            ]),
        )


async def handle_monitor_callback(query, context, data: str) -> None:
    """Handle monitor-related callbacks."""
    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    monitor_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None
    
    if action == "view" and monitor_id:
        # Show monitor details
        async with get_session() as session:
            monitor = await crud.get_monitor(session, monitor_id)
            if not monitor:
                await query.edit_message_text("❌ Monitor not found.")
                return
            
            # Safe access to properties
            status = monitor.status or "unknown"
            monitor_type = monitor.type or "unknown"
            
            status_icon = "✅" if status == "active" else "⏸️" if status == "paused" else "❌"
            type_icon = {"price": "💰", "job": "💼", "news": "📰", "stock": "📈", "website": "🌐"}.get(monitor_type, "📊")
            
            # Get symbol for stock monitors
            symbol_info = ""
            if monitor_type == "stock":
                symbol = monitor.config.get("symbol", "") if monitor.config else ""
                if symbol:
                    symbol_info = f"\n*Symbol:* {symbol}"
            
            # Safe date formatting
            last_checked = monitor.last_checked_at.strftime('%Y-%m-%d %H:%M') if monitor.last_checked_at else 'Never'
            created = monitor.created_at.strftime('%Y-%m-%d %H:%M') if monitor.created_at else 'Unknown'
            
            details = f"""
{type_icon} *{monitor.name or 'Unnamed'}*

*Status:* {status_icon} {status.title()}
*Type:* {monitor_type.title()}{symbol_info}
*URL:* {monitor.url or 'N/A'}
*Check Interval:* Every {monitor.check_interval or 60} minutes
*Last Checked:* {last_checked}
*Last Value:* {monitor.last_value or 'N/A'}
*Created:* {created}
            """
            
            # Action buttons based on status
            buttons = []
            buttons.append([InlineKeyboardButton("🔄 Check Now", callback_data=f"monitor:check:{monitor_id}")])
            if monitor.status == "active":
                buttons.append([InlineKeyboardButton("⏸️ Pause", callback_data=f"monitor:pause:{monitor_id}")])
            else:
                buttons.append([InlineKeyboardButton("▶️ Resume", callback_data=f"monitor:resume:{monitor_id}")])
            
            buttons.append([InlineKeyboardButton("🗑️ Delete", callback_data=f"monitor:delete:{monitor_id}")])
            buttons.append([InlineKeyboardButton("« Back to Monitors", callback_data="menu:monitors")])
            
            await safe_edit_message(
                query,
                details.strip(),
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(buttons),
            )
        return
    
    elif action == "check" and monitor_id:
        await query.answer("🔄 Checking... Please wait.")
        async with get_session() as session:
            monitor = await crud.get_monitor(session, monitor_id)
            if not monitor:
                await query.edit_message_text("❌ Monitor not found.")
                return
            
            # Store old value for comparison
            old_value = monitor.last_value
            user = await crud.get_user(session, monitor.user_id)
            telegram_id = user.telegram_id if user else None
            
            result = None
            error = None
            new_value = None
            
            try:
                if monitor.type == "price" and monitor.url:
                    # Use EcommerceScraper with Playwright for better results
                    from scrapers import EcommerceScraper
                    
                    url_lower = monitor.url.lower()
                    
                    # Determine if Playwright is needed (Amazon, complex sites)
                    needs_playwright = "amazon" in url_lower
                    
                    if needs_playwright:
                        # Use Playwright-based scraper for Amazon
                        scraper = EcommerceScraper(use_playwright=True)
                        scraped_data = await scraper.scrape(monitor.url)
                        
                        if scraped_data.success:
                            data = scraped_data.data
                            price = data.get("price")
                            title = data.get("title", "Product")[:50]
                            currency = data.get("currency", "USD")
                            
                            # Currency symbols
                            currency_symbols = {"USD": "$", "EUR": "€", "GBP": "£", "TRY": "₺", "JPY": "¥"}
                            symbol = currency_symbols.get(currency, currency)
                            
                            if price:
                                # Format price properly for Turkish Lira
                                if currency == "TRY":
                                    price_str = f"{price:,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")
                                else:
                                    price_str = f"{symbol}{price:,.2f}"
                                
                                new_value = price_str
                                await crud.update_monitor(
                                    session,
                                    monitor_id,
                                    last_value=price_str,
                                    last_checked_at=datetime.utcnow(),
                                    last_error=None,
                                )
                                result = {"price": price, "title": title, "currency": currency}
                            else:
                                error = "Price not found on page"
                        else:
                            error = scraped_data.error or "Failed to scrape product page"
                    else:
                        # Use simple HTTP for Walmart and other sites
                        headers = {
                            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                            "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
                            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                        }
                        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                            response = await client.get(monitor.url, headers=headers)
                            html = response.text
                            soup = BeautifulSoup(html, "html.parser")
                            
                            price = None
                            title = "Unknown"
                            currency = "$"
                            
                            if "walmart" in url_lower:
                                # Walmart selectors
                                price_selectors = [
                                    "[itemprop='price']",
                                    ".price-characteristic",
                                    "[data-automation='product-price'] span",
                                    ".prod-PriceHero span",
                                    ".price-group",
                                ]
                                
                                for selector in price_selectors:
                                    elem = soup.select_one(selector)
                                    if elem:
                                        price_text = elem.get_text(strip=True)
                                        price_match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
                                        if price_match:
                                            price = price_match.group(1).replace(",", "")
                                            break
                                
                                # Try JSON-LD data
                                if not price:
                                    script_tags = soup.find_all("script", type="application/ld+json")
                                    for script in script_tags:
                                        try:
                                            import json
                                            data = json.loads(script.string)
                                            if isinstance(data, dict):
                                                if "offers" in data:
                                                    price = str(data["offers"].get("price", ""))
                                                elif "@graph" in data:
                                                    for item in data["@graph"]:
                                                        if "offers" in item:
                                                            price = str(item["offers"].get("price", ""))
                                                            break
                                        except:
                                            pass
                                
                                title_elem = soup.select_one("[itemprop='name'], h1.prod-ProductTitle")
                                title = title_elem.get_text(strip=True)[:50] if title_elem else "Walmart Product"
                            
                            else:
                                # Generic price selectors
                                price_selectors = [
                                    ".price", ".product-price", "[itemprop='price']",
                                    ".current-price", ".sale-price", ".regular-price",
                                ]
                                
                                for selector in price_selectors:
                                    elem = soup.select_one(selector)
                                    if elem:
                                        price_text = elem.get_text(strip=True)
                                        price_match = re.search(r'[\$€£₺]?([\d,]+\.?\d*)', price_text)
                                        if price_match:
                                            price = price_match.group(1).replace(",", "")
                                            break
                                
                                title_elem = soup.select_one("h1, .product-title, .product-name")
                                title = title_elem.get_text(strip=True)[:50] if title_elem else "Product"
                            
                            if price:
                                price_str = f"{currency}{price}"
                                new_value = price_str
                                await crud.update_monitor(
                                    session,
                                    monitor_id,
                                    last_value=price_str,
                                    last_checked_at=datetime.utcnow(),
                                    last_error=None,
                                )
                                result = {"price": price, "title": title}
                            else:
                                error = f"Could not extract price (Status: {response.status_code})"
                            
                elif monitor.type == "stock":
                    from scrapers import StockScraper
                    symbol = monitor.config.get("symbol", "")
                    if not symbol:
                        error = "No symbol configured for this monitor"
                    else:
                        scraper = StockScraper()
                        scraped_data = await scraper.scrape(symbol, monitor_type="stock")
                        
                        if scraped_data.success:
                            data = scraped_data.data
                            display_value = data.get("display_value", f"${data.get('price', 0):,.2f}")
                            await crud.update_monitor(
                                session,
                                monitor_id,
                                last_value=display_value,
                                last_checked_at=datetime.utcnow(),
                                last_error=None,
                            )
                            result = {
                                "symbol": data.get("symbol"),
                                "price": data.get("price"),
                                "change_percent": data.get("change_percent_24h"),
                                "display_value": display_value,
                            }
                        else:
                            error = scraped_data.error or "Failed to fetch stock price"
                
                elif monitor.type == "news":
                    # Scrape news from RSS feeds
                    from scrapers import NewsScraper
                    config = monitor.config or {}
                    keywords = config.get("keywords", [])
                    
                    scraper = NewsScraper()
                    
                    # Use Reddit tech RSS as default
                    feed_url = "https://www.reddit.com/r/technology/.rss"
                    scraped_data = await scraper.scrape_rss(feed_url, keywords=keywords, max_items=10)
                    
                    if scraped_data.success:
                        articles = scraped_data.data.get("articles", [])
                        count = len(articles)
                        if count > 0:
                            latest_title = articles[0].get("title", "")[:50]
                            display_value = f"{count} articles found. Latest: {latest_title}..."
                        else:
                            display_value = "No matching articles found"
                        
                        await crud.update_monitor(
                            session,
                            monitor_id,
                            last_value=display_value,
                            last_checked_at=datetime.utcnow(),
                            last_error=None,
                        )
                        result = {"articles": count, "latest": latest_title if count > 0 else None}
                    else:
                        error = scraped_data.error or "Failed to fetch news"
                
                else:
                    result = {"message": "Check completed"}
            except Exception as e:
                error = str(e)
                logger.error(f"Error checking monitor {monitor_id}: {e}", exc_info=True)
            
            if error:
                await crud.update_monitor(
                    session,
                    monitor_id,
                    last_error=error,
                    last_checked_at=datetime.utcnow(),
                )
        
        # Send notification if price changed
        if new_value and old_value and new_value != old_value and telegram_id:
            try:
                # Parse prices for comparison
                old_num = re.sub(r'[^\d.]', '', old_value.replace(',', ''))
                new_num = re.sub(r'[^\d.]', '', new_value.replace(',', ''))
                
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
                        
                        from telegram import Bot
                        bot = Bot(token=settings.telegram_bot_token)
                        message = f"""
{emoji} *{title}*

📦 *{monitor.name}*

💰 *Eski Fiyat:* {old_value}
💰 *Yeni Fiyat:* {new_value}

📊 *Değişim:* {change_pct:+.1f}%
"""
                        reply_markup = None
                        if monitor.url:
                            reply_markup = InlineKeyboardMarkup([
                                [InlineKeyboardButton("🔗 Ürüne Git", url=monitor.url)]
                            ])
                        
                        await bot.send_message(
                            chat_id=telegram_id,
                            text=message,
                            parse_mode="Markdown",
                            reply_markup=reply_markup,
                        )
                        logger.info(f"Price change notification sent to {telegram_id}")
            except Exception as e:
                logger.error(f"Failed to send price notification: {e}")
        
        # Refresh view - handle message editing errors gracefully
        try:
            await handle_monitor_callback(query, context, f"monitor:view:{monitor_id}")
        except Exception as e:
            if "Message is not modified" in str(e):
                # Message is the same, just acknowledge
                await query.answer("✅ Check completed")
            else:
                logger.error(f"Error refreshing monitor view: {e}")
                await query.answer("✅ Check completed", show_alert=False)
        return
    
    elif action == "pause" and monitor_id:
        async with get_session() as session:
            await crud.update_monitor(session, monitor_id, status="paused")
        await query.answer("⏸️ Monitor paused!")
        # Refresh view
        await handle_monitor_callback(query, context, f"monitor:view:{monitor_id}")
        return
    
    elif action == "resume" and monitor_id:
        async with get_session() as session:
            await crud.update_monitor(session, monitor_id, status="active")
        await query.answer("▶️ Monitor resumed!")
        # Refresh view
        await handle_monitor_callback(query, context, f"monitor:view:{monitor_id}")
        return
    
    elif action == "delete" and monitor_id:
        async with get_session() as session:
            await crud.delete_monitor(session, monitor_id)
        await query.answer("🗑️ Monitor deleted!")
        # Go back to monitors list
        await handle_menu_callback(query, context, "menu:monitors")
        return
    
    elif action == "price":
        await query.edit_message_text(
            "💰 *Price Tracker*\n\nWhich site would you like to monitor?",
            parse_mode="Markdown",
            reply_markup=ecommerce_site_keyboard(),
        )
    elif action == "job":
        await query.edit_message_text(
            "💼 *Job Alert*\n\nSelect a job board:",
            parse_mode="Markdown",
            reply_markup=job_source_keyboard(),
        )
    elif action == "news":
        await query.edit_message_text(
            "📰 *News Tracker*\n\nSelect a news source:",
            parse_mode="Markdown",
            reply_markup=news_source_keyboard(),
        )
    elif action == "stock":
        await query.edit_message_text(
            "📈 *Stock/Crypto Monitor*\n\nPlease send the ticker symbol (e.g., AAPL, BTC):",
            parse_mode="Markdown",
        )
        context.user_data["awaiting"] = "stock_symbol"
    elif action == "website":
        await query.edit_message_text(
            "🌐 *Website Monitor*\n\nPlease send the URL you want to monitor:",
            parse_mode="Markdown",
        )
        context.user_data["awaiting"] = "website_url"


async def handle_nav_callback(query, context, data: str) -> None:
    """Handle navigation callbacks."""
    action = data.split(":")[1]
    
    if action == "back" or action == "home":
        await query.edit_message_text(
            "🤖 *AutoFlow Bot*\n\nWhat would you like to do?",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )


async def handle_confirm_callback(query, context, data: str) -> None:
    """Handle confirmation callbacks."""
    parts = data.split(":")
    response = parts[1]  # yes or no
    action = parts[2] if len(parts) > 2 else ""
    
    if response == "yes":
        await query.edit_message_text("✅ Action confirmed!")
    else:
        await query.edit_message_text("❌ Action cancelled.")


async def handle_admin_callback(query, context, data: str) -> None:
    """Handle admin callbacks."""
    user_id = query.from_user.id
    
    if user_id not in settings.admin_ids:
        await query.answer("⛔ Admin access required", show_alert=True)
        return
    
    action = data.split(":")[1]
    
    if action == "stats":
        await query.edit_message_text(
            "📊 *System Statistics*\n\n"
            "👥 Total Users: Loading...\n"
            "📊 Active Monitors: Loading...\n"
            "🔔 Notifications Sent: Loading...\n",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("« Back", callback_data="admin:panel")],
            ]),
        )


async def handle_site_callback(query, context, data: str) -> None:
    """Handle e-commerce site callbacks."""
    site = data.split(":")[1]
    context.user_data["monitor_site"] = site
    
    await query.edit_message_text(
        f"🔗 *Add Price Monitor*\n\nSelected: {site.title()}\n\nPlease send the product URL:",
        parse_mode="Markdown",
    )
    context.user_data["awaiting"] = "product_url"


async def handle_job_callback(query, context, data: str) -> None:
    """Handle job source callbacks."""
    source = data.split(":")[1]
    context.user_data["job_source"] = source
    
    await query.edit_message_text(
        f"💼 *Add Job Alert*\n\nSource: {source.title()}\n\n"
        "Please send keywords to search for (comma separated):\n"
        "Example: python, remote, senior",
        parse_mode="Markdown",
    )
    context.user_data["awaiting"] = "job_keywords"


async def handle_news_callback(query, context, data: str) -> None:
    """Handle news source callbacks."""
    source = data.split(":")[1]
    context.user_data["news_source"] = source
    
    await query.edit_message_text(
        f"📰 *Add News Tracker*\n\nSource: {source.title()}\n\n"
        "Please send keywords to filter by (comma separated):\n"
        "Example: AI, technology, startup",
        parse_mode="Markdown",
    )
    context.user_data["awaiting"] = "news_keywords"


async def handle_settings_callback(query, context, data: str) -> None:
    """Handle settings callbacks."""
    setting = data.split(":")[1]
    
    if setting == "notifications":
        await query.edit_message_text(
            "🔔 *Notification Settings*\n\n"
            "Configure when you receive notifications:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ All Alerts", callback_data="notify:all")],
                [InlineKeyboardButton("⚠️ Important Only", callback_data="notify:important")],
                [InlineKeyboardButton("🔕 Mute All", callback_data="notify:mute")],
                [InlineKeyboardButton("« Back", callback_data="menu:settings")],
            ]),
        )
    
    elif setting == "channels":
        await query.edit_message_text(
            "📱 *Notification Channels*\n\n"
            "Select where to receive notifications:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📱 Telegram Only", callback_data="channel:telegram")],
                [InlineKeyboardButton("📧 Telegram + Email", callback_data="channel:telegram_email")],
                [InlineKeyboardButton("🔔 All Channels", callback_data="channel:all")],
                [InlineKeyboardButton("« Back", callback_data="menu:settings")],
            ]),
        )
    
    elif setting == "frequency":
        await query.edit_message_text(
            "⏰ *Check Frequency*\n\n"
            "How often should monitors check for updates?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🚀 Every 15 min", callback_data="freq:15")],
                [InlineKeyboardButton("⚡ Every 30 min", callback_data="freq:30")],
                [InlineKeyboardButton("🕐 Every 1 hour", callback_data="freq:60")],
                [InlineKeyboardButton("🕑 Every 2 hours", callback_data="freq:120")],
                [InlineKeyboardButton("🕕 Every 6 hours", callback_data="freq:360")],
                [InlineKeyboardButton("« Back", callback_data="menu:settings")],
            ]),
        )


async def handle_notify_callback(query, context, data: str) -> None:
    """Handle notification preference callbacks."""
    preference = data.split(":")[1]
    user = query.from_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if db_user:
            # Update user notification preference
            if preference == "all":
                await crud.update_user(session, db_user.id, is_subscribed=True)
                message = "✅ You will receive all notifications!"
            elif preference == "important":
                await crud.update_user(session, db_user.id, is_subscribed=True)
                message = "⚠️ You will only receive important notifications!"
            elif preference == "mute":
                await crud.update_user(session, db_user.id, is_subscribed=False)
                message = "🔕 Notifications muted!"
            else:
                message = "Settings updated!"
    
    await query.answer(message, show_alert=True)
    # Go back to settings
    await query.edit_message_text(
        "⚙️ *Settings*\n\nConfigure your preferences:",
        parse_mode="Markdown",
        reply_markup=settings_keyboard(),
    )


async def handle_channel_callback(query, context, data: str) -> None:
    """Handle channel preference callbacks."""
    channel = data.split(":")[1]
    user = query.from_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if db_user:
            channels = {"telegram": True}
            if channel == "telegram_email":
                channels["email"] = True
            elif channel == "all":
                channels["email"] = True
                channels["discord"] = True
            
            await crud.update_user(session, db_user.id, notification_channels=channels)
    
    await query.answer("✅ Channel preferences saved!", show_alert=True)
    await query.edit_message_text(
        "⚙️ *Settings*\n\nConfigure your preferences:",
        parse_mode="Markdown",
        reply_markup=settings_keyboard(),
    )


async def handle_frequency_callback(query, context, data: str) -> None:
    """Handle frequency preference callbacks."""
    freq = int(data.split(":")[1])
    user = query.from_user
    
    async with get_session() as session:
        db_user = await crud.get_user_by_telegram_id(session, user.id)
        if db_user:
            # Update all user's monitors with new frequency
            monitors = await crud.get_user_monitors(session, db_user.id)
            for monitor in monitors:
                await crud.update_monitor(session, monitor.id, check_interval=freq)
    
    await query.answer(f"✅ Check frequency set to {freq} minutes!", show_alert=True)
    await query.edit_message_text(
        "⚙️ *Settings*\n\nConfigure your preferences:",
        parse_mode="Markdown",
        reply_markup=settings_keyboard(),
    )
