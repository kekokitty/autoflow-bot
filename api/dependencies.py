"""
AutoFlow Bot - API Dependencies
FastAPI dependency injection utilities
"""

from typing import Generator, Optional
import secrets

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings
from database.session import get_session
from database import crud
from database.models import User, UserRole
from utils.logger import logger


# Security schemes
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


async def get_db() -> AsyncSession:
    """Get database session dependency."""
    async with get_session() as session:
        yield session


async def get_api_key(
    api_key: Optional[str] = Security(api_key_header),
) -> Optional[str]:
    """Extract API key from header."""
    return api_key


async def get_bearer_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme),
) -> Optional[str]:
    """Extract bearer token from header."""
    if credentials:
        return credentials.credentials
    return None


async def get_current_user(
    api_key: Optional[str] = Depends(get_api_key),
    token: Optional[str] = Depends(get_bearer_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Get current authenticated user.
    
    Supports both API key and bearer token authentication.
    """
    user = None
    
    # Try API key authentication
    if api_key:
        # In production, validate against stored API keys
        # For now, check against admin API key
        if api_key == settings.api_secret_key:
            # Return first admin user or create system user
            users = await crud.get_all_users(db, limit=1)
            if users:
                user = users[0]
            else:
                # Create system user
                user = await crud.create_user(
                    db,
                    telegram_id=None,
                    username="system",
                    first_name="System",
                    role=UserRole.ADMIN,
                )
    
    # Try bearer token (Telegram user ID for now)
    if not user and token:
        try:
            telegram_id = int(token)
            user = await crud.get_user_by_telegram_id(db, telegram_id)
        except ValueError:
            pass
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user."""
    # Could add additional checks here (banned, inactive, etc.)
    return current_user


async def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require admin role for access."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


def generate_api_key() -> str:
    """Generate a secure API key."""
    return f"af_{secrets.token_urlsafe(32)}"


class RateLimiter:
    """Simple rate limiter for API endpoints."""
    
    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self._requests: dict = {}
    
    async def __call__(
        self,
        api_key: Optional[str] = Depends(get_api_key),
    ) -> bool:
        """Check rate limit."""
        # Simple implementation - in production use Redis
        import time
        
        key = api_key or "anonymous"
        current_time = time.time()
        
        # Clean old entries
        if key in self._requests:
            self._requests[key] = [
                t for t in self._requests[key]
                if current_time - t < 60
            ]
        else:
            self._requests[key] = []
        
        # Check limit
        if len(self._requests[key]) >= self.requests_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
            )
        
        # Record request
        self._requests[key].append(current_time)
        return True


# Rate limiter instances
rate_limit = RateLimiter(requests_per_minute=60)
rate_limit_strict = RateLimiter(requests_per_minute=10)
