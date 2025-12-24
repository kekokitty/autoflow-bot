"""
AutoFlow Bot - Telegram Bot Setup
Main Telegram bot configuration and handlers
"""

import asyncio
from typing import Optional

from loguru import logger
from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from bot.commands import (
    admin_command,
    broadcast_command,
    cancel_command,
    help_command,
    report_command,
    settings_command,
    start_command,
    stats_command,
    subscribe_command,
    unsubscribe_command,
    users_command,
    handle_message,
    get_broadcast_handler,
    monitors_command,
    add_monitor_command,
)
from bot.keyboards import callback_handler
from config.settings import settings
from database import db_manager


class AutoFlowBot:
    """Main Telegram bot class."""
    
    def __init__(self, token: Optional[str] = None):
        self.token = token or settings.telegram_bot_token
        self.application: Optional[Application] = None
        self._is_running = False
    
    async def setup(self) -> None:
        """Set up the bot application."""
        logger.info("Setting up AutoFlow Bot...")
        
        # Build application
        builder = ApplicationBuilder().token(self.token)
        
        # Set defaults
        builder.concurrent_updates(True)
        builder.connection_pool_size(8)
        builder.read_timeout(30)
        builder.write_timeout(30)
        
        self.application = builder.build()
        
        # Register handlers
        self._register_handlers()
        
        # Initialize database
        await db_manager.init()
        
        logger.info("AutoFlow Bot setup complete")
    
    def _register_handlers(self) -> None:
        """Register all command and message handlers."""
        if not self.application:
            raise RuntimeError("Application not initialized")
        
        # User commands
        self.application.add_handler(CommandHandler("start", start_command))
        self.application.add_handler(CommandHandler("help", help_command))
        self.application.add_handler(CommandHandler("subscribe", subscribe_command))
        self.application.add_handler(CommandHandler("unsubscribe", unsubscribe_command))
        self.application.add_handler(CommandHandler("stats", stats_command))
        self.application.add_handler(CommandHandler("settings", settings_command))
        self.application.add_handler(CommandHandler("report", report_command))
        
        # Admin commands
        self.application.add_handler(CommandHandler("admin", admin_command))
        self.application.add_handler(CommandHandler("users", users_command))
        
        # Add monitor command
        self.application.add_handler(CommandHandler("add_monitor", add_monitor_command))
        self.application.add_handler(CommandHandler("monitors", monitors_command))
        
        # Broadcast conversation handler
        self.application.add_handler(get_broadcast_handler())
        
        # Cancel command (works in any conversation)
        self.application.add_handler(CommandHandler("cancel", cancel_command))
        
        # Callback query handler for inline keyboards
        self.application.add_handler(CallbackQueryHandler(callback_handler))
        
        # Message handler for text input
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        
        # Error handler
        self.application.add_error_handler(self._error_handler)
        
        logger.info("All handlers registered")
    
    async def _error_handler(self, update: object, context) -> None:
        """Handle errors in the bot."""
        logger.error(f"Bot error: {context.error}", exc_info=context.error)
        
        if isinstance(update, Update) and update.effective_message:
            try:
                await update.effective_message.reply_text(
                    "❌ An error occurred. Please try again later."
                )
            except Exception:
                pass
    
    async def start(self) -> None:
        """Start the bot."""
        if self._is_running:
            logger.warning("Bot is already running")
            return
        
        await self.setup()
        
        logger.info("Starting AutoFlow Bot...")
        
        # Initialize and start polling
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(
            drop_pending_updates=True,
            allowed_updates=Update.ALL_TYPES,
        )
        
        self._is_running = True
        logger.info("AutoFlow Bot is running!")
        
        # Keep running until stopped
        while self._is_running:
            await asyncio.sleep(1)
    
    async def stop(self) -> None:
        """Stop the bot."""
        if not self._is_running:
            return
        
        logger.info("Stopping AutoFlow Bot...")
        
        self._is_running = False
        
        if self.application:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
        
        await db_manager.close()
        
        logger.info("AutoFlow Bot stopped")
    
    async def send_message(
        self,
        chat_id: int,
        text: str,
        parse_mode: str = "Markdown",
        **kwargs,
    ) -> bool:
        """Send a message to a chat."""
        if not self.application:
            return False
        
        try:
            await self.application.bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode=parse_mode,
                **kwargs,
            )
            return True
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return False
    
    async def broadcast(
        self,
        user_ids: list[int],
        text: str,
        parse_mode: str = "Markdown",
    ) -> dict:
        """Broadcast a message to multiple users."""
        results = {"sent": 0, "failed": 0, "errors": []}
        
        for user_id in user_ids:
            try:
                await self.send_message(user_id, text, parse_mode)
                results["sent"] += 1
                await asyncio.sleep(0.1)  # Rate limiting
            except Exception as e:
                results["failed"] += 1
                results["errors"].append({"user_id": user_id, "error": str(e)})
        
        return results


# Global bot instance
bot = AutoFlowBot()


async def run_bot() -> None:
    """Run the bot (entry point)."""
    try:
        await bot.start()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    finally:
        await bot.stop()
