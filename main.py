"""
AutoFlow Bot - Main Entry Point
Application initialization and startup
"""

import asyncio
import os
import signal
import sys
from typing import Optional

# Set environment variables before importing settings
# This ensures the bot token is always available
if not os.environ.get("TELEGRAM_BOT_TOKEN"):
    os.environ["TELEGRAM_BOT_TOKEN"] = "8495708319:AAGWB-gCQchTs8GC3i9vGDfRPk4Dcype6SE"
if not os.environ.get("TELEGRAM_ADMIN_IDS"):
    os.environ["TELEGRAM_ADMIN_IDS"] = "732733232"

import uvicorn

from config.settings import settings
from utils.logger import logger
from database.session import init_db, close_db
from bot.telegram_bot import AutoFlowBot


class Application:
    """Main application orchestrator."""
    
    def __init__(self):
        self.bot: Optional[AutoFlowBot] = None
        self.api_server = None
        self._shutdown_event = asyncio.Event()
    
    async def start(self):
        """Start all application components."""
        logger.info("🚀 Starting AutoFlow Bot...")
        
        # Initialize database
        logger.info("Initializing database...")
        await init_db()
        
        # Start Telegram bot
        if settings.telegram_bot_token:
            logger.info("Starting Telegram bot...")
            self.bot = AutoFlowBot()
            await self.bot.start()
        else:
            logger.warning("Telegram bot token not configured, skipping bot startup")
        
        logger.info("✅ AutoFlow Bot started successfully!")
        logger.info(f"🔗 API available at: http://{settings.api_host}:{settings.api_port}")
        
        # Wait for shutdown signal
        await self._shutdown_event.wait()
    
    async def stop(self):
        """Stop all application components."""
        logger.info("🛑 Shutting down AutoFlow Bot...")
        
        # Stop Telegram bot
        if self.bot:
            await self.bot.stop()
        
        # Close database connections
        await close_db()
        
        logger.info("👋 AutoFlow Bot stopped.")
    
    def shutdown(self):
        """Trigger graceful shutdown."""
        self._shutdown_event.set()


def setup_signal_handlers(app: Application):
    """Setup signal handlers for graceful shutdown."""
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}")
        app.shutdown()
    
    if sys.platform != "win32":
        signal.signal(signal.SIGTERM, signal_handler)
        signal.signal(signal.SIGINT, signal_handler)
    else:
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGBREAK, signal_handler)


async def run_api():
    """Run FastAPI server."""
    from api.main import app as fastapi_app
    
    config = uvicorn.Config(
        fastapi_app,
        host=settings.api_host,
        port=settings.api_port,
        log_level="info" if settings.debug else "warning",
        reload=settings.debug,
    )
    server = uvicorn.Server(config)
    await server.serve()


async def main():
    """Main entry point."""
    app = Application()
    setup_signal_handlers(app)
    
    try:
        # Run both bot and API concurrently
        await asyncio.gather(
            app.start(),
            run_api(),
        )
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    except Exception as e:
        logger.error(f"Application error: {e}")
        raise
    finally:
        await app.stop()


def run_bot_only():
    """Run only the Telegram bot (without API)."""
    async def _run():
        app = Application()
        setup_signal_handlers(app)
        
        try:
            await app.start()
        except KeyboardInterrupt:
            pass
        finally:
            await app.stop()
    
    asyncio.run(_run())


def run_api_only():
    """Run only the API server (without bot)."""
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
    )


def run_worker():
    """Run Celery worker."""
    from tasks.celery_app import celery_app
    
    celery_app.worker_main([
        "worker",
        "--loglevel=INFO",
        "--concurrency=4",
    ])


def run_beat():
    """Run Celery beat scheduler."""
    from tasks.celery_app import celery_app
    
    celery_app.Beat(loglevel="INFO").run()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="AutoFlow Bot")
    parser.add_argument(
        "--mode",
        choices=["all", "bot", "api", "worker", "beat"],
        default="all",
        help="Run mode (default: all)",
    )
    
    args = parser.parse_args()
    
    if args.mode == "all":
        asyncio.run(main())
    elif args.mode == "bot":
        run_bot_only()
    elif args.mode == "api":
        run_api_only()
    elif args.mode == "worker":
        run_worker()
    elif args.mode == "beat":
        run_beat()
