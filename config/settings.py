"""
AutoFlow Bot - Configuration Settings
Centralized configuration management using Pydantic Settings
"""

from functools import lru_cache
from typing import List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


import os
from pathlib import Path

# Find .env file - check current dir, parent dir, and autoflow-bot dir
def find_env_file():
    """Find .env file in various locations."""
    possible_paths = [
        Path(".env"),
        Path("autoflow-bot/.env"),
        Path(__file__).parent.parent / ".env",  # autoflow-bot/.env
        Path(__file__).parent.parent.parent / ".env",  # bot/.env
    ]
    for path in possible_paths:
        if path.exists():
            return str(path)
    return ".env"  # Default fallback


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=find_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )
    
    # ============================================
    # Application
    # ============================================
    app_name: str = Field(default="AutoFlow Bot")
    app_env: str = Field(default="development")
    debug: bool = Field(default=False)
    log_level: str = Field(default="INFO")
    
    # ============================================
    # Telegram Bot
    # ============================================
    telegram_bot_token: str = Field(default="")
    telegram_admin_ids: str = Field(default="")
    telegram_webhook_url: Optional[str] = Field(default=None)
    telegram_webhook_secret: Optional[str] = Field(default=None)
    
    @property
    def admin_ids(self) -> List[int]:
        """Parse admin IDs from comma-separated string."""
        if not self.telegram_admin_ids:
            return []
        return [int(id.strip()) for id in self.telegram_admin_ids.split(",") if id.strip()]
    
    # ============================================
    # Discord
    # ============================================
    discord_webhook_url: Optional[str] = Field(default=None)
    
    # ============================================
    # Database
    # ============================================
    database_url: str = Field(
        default="sqlite+aiosqlite:///./autoflow.db"
    )
    database_pool_size: int = Field(default=20)
    database_max_overflow: int = Field(default=10)
    
    @property
    def sync_database_url(self) -> str:
        """Get synchronous database URL for Alembic."""
        return self.database_url.replace("+asyncpg", "")
    
    # ============================================
    # Redis
    # ============================================
    redis_url: str = Field(default="redis://localhost:6379/0")
    redis_cache_ttl: int = Field(default=3600)
    
    # ============================================
    # Celery
    # ============================================
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")
    
    # ============================================
    # Email
    # ============================================
    smtp_host: str = Field(default="smtp.gmail.com")
    smtp_port: int = Field(default=587)
    smtp_user: Optional[str] = Field(default=None)
    smtp_password: Optional[str] = Field(default=None)
    smtp_from_email: str = Field(default="noreply@autoflow.bot")
    smtp_from_name: str = Field(default="AutoFlow Bot")
    smtp_use_tls: bool = Field(default=True)
    sendgrid_api_key: Optional[str] = Field(default=None)
    
    # ============================================
    # API
    # ============================================
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    api_secret_key: str = Field(default="change-this-in-production")
    api_access_token_expire_minutes: int = Field(default=30)
    api_cors_origins: str = Field(default="http://localhost:3000")
    
    @property
    def cors_origins(self) -> List[str]:
        """Parse CORS origins from comma-separated string."""
        return [origin.strip() for origin in self.api_cors_origins.split(",")]
    
    # ============================================
    # Scraping
    # ============================================
    scrape_delay_min: int = Field(default=2)
    scrape_delay_max: int = Field(default=5)
    scrape_max_retries: int = Field(default=3)
    scrape_timeout: int = Field(default=30)
    proxy_url: Optional[str] = Field(default=None)
    
    # ============================================
    # Monitoring
    # ============================================
    sentry_dsn: Optional[str] = Field(default=None)
    prometheus_enabled: bool = Field(default=True)
    prometheus_port: int = Field(default=9090)
    
    # ============================================
    # Rate Limiting
    # ============================================
    rate_limit_requests: int = Field(default=100)
    rate_limit_period: int = Field(default=60)
    
    # ============================================
    # User Limits
    # ============================================
    max_monitors_per_user: int = Field(default=20)
    default_check_interval: int = Field(default=60)  # minutes
    
    # ============================================
    # Notifications
    # ============================================
    notification_batch_size: int = Field(default=10)
    notification_delay: float = Field(default=1.0)
    critical_channels: str = Field(default="telegram,discord,email")
    normal_channels: str = Field(default="telegram")
    
    @property
    def critical_notification_channels(self) -> List[str]:
        """Parse critical notification channels."""
        return [ch.strip() for ch in self.critical_channels.split(",")]
    
    @property
    def normal_notification_channels(self) -> List[str]:
        """Parse normal notification channels."""
        return [ch.strip() for ch in self.normal_channels.split(",")]
    
    # ============================================
    # External APIs
    # ============================================
    alpha_vantage_api_key: Optional[str] = Field(default=None)
    coingecko_api_key: Optional[str] = Field(default=None)
    news_api_key: Optional[str] = Field(default=None)
    
    # ============================================
    # Feature Flags
    # ============================================
    enable_discord: bool = Field(default=True)
    enable_email: bool = Field(default=True)
    enable_dashboard: bool = Field(default=True)
    enable_stock_monitor: bool = Field(default=True)
    enable_crypto_monitor: bool = Field(default=True)
    
    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        upper_v = v.upper()
        if upper_v not in valid_levels:
            raise ValueError(f"Log level must be one of {valid_levels}")
        return upper_v
    
    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, v: str) -> str:
        """Validate application environment."""
        valid_envs = ["development", "staging", "production"]
        lower_v = v.lower()
        if lower_v not in valid_envs:
            raise ValueError(f"Environment must be one of {valid_envs}")
        return lower_v
    
    @property
    def is_production(self) -> bool:
        """Check if running in production."""
        return self.app_env == "production"
    
    @property
    def is_development(self) -> bool:
        """Check if running in development."""
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
