"""
AutoFlow Bot - Helper Utilities
Common utility functions used throughout the application
"""

import asyncio
import hashlib
import random
import re
import string
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, TypeVar, Union
from urllib.parse import urlparse

import humanize
import pytz
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

T = TypeVar("T")


# ============================================
# String Utilities
# ============================================

def generate_random_string(length: int = 32) -> str:
    """Generate a random alphanumeric string."""
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=length))


def generate_api_key() -> str:
    """Generate a secure API key."""
    return f"af_{generate_random_string(40)}"


def truncate_string(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate a string to a maximum length."""
    if len(text) <= max_length:
        return text
    return text[: max_length - len(suffix)] + suffix


def slugify(text: str) -> str:
    """Convert text to URL-friendly slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = re.sub(r"^-+|-+$", "", text)
    return text


def sanitize_html(text: str) -> str:
    """Remove HTML tags from text."""
    return re.sub(r"<[^>]+>", "", text)


def extract_numbers(text: str) -> List[float]:
    """Extract all numbers from text."""
    pattern = r"[-+]?\d*\.?\d+"
    matches = re.findall(pattern, text)
    return [float(m) for m in matches]


def hash_string(text: str) -> str:
    """Generate SHA-256 hash of string."""
    return hashlib.sha256(text.encode()).hexdigest()


# ============================================
# URL Utilities
# ============================================

def is_valid_url(url: str) -> bool:
    """Check if URL is valid."""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    parsed = urlparse(url)
    return parsed.netloc


def normalize_url(url: str) -> str:
    """Normalize URL by removing trailing slashes and fragments."""
    url = url.rstrip("/")
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


# ============================================
# Date/Time Utilities
# ============================================

def utc_now() -> datetime:
    """Get current UTC datetime."""
    return datetime.now(pytz.UTC)


def format_datetime(dt: datetime, format_str: str = "%Y-%m-%d %H:%M:%S") -> str:
    """Format datetime to string."""
    return dt.strftime(format_str)


def parse_datetime(date_str: str, format_str: str = "%Y-%m-%d %H:%M:%S") -> datetime:
    """Parse string to datetime."""
    return datetime.strptime(date_str, format_str)


def time_ago(dt: datetime) -> str:
    """Get human-readable time ago string."""
    return humanize.naturaltime(dt)


def time_until(dt: datetime) -> str:
    """Get human-readable time until string."""
    return humanize.naturaltime(dt)


def add_days(dt: datetime, days: int) -> datetime:
    """Add days to datetime."""
    return dt + timedelta(days=days)


def is_within_hours(dt: datetime, hours: int) -> bool:
    """Check if datetime is within the last N hours."""
    threshold = utc_now() - timedelta(hours=hours)
    return dt >= threshold


# ============================================
# Number Utilities
# ============================================

def format_currency(
    amount: float,
    currency: str = "USD",
    locale: str = "en_US",
) -> str:
    """Format number as currency."""
    symbols = {"USD": "$", "EUR": "€", "GBP": "£", "TRY": "₺"}
    symbol = symbols.get(currency, currency)
    return f"{symbol}{amount:,.2f}"


def format_percentage(value: float, decimals: int = 2) -> str:
    """Format number as percentage."""
    return f"{value:.{decimals}f}%"


def calculate_percentage_change(old_value: float, new_value: float) -> float:
    """Calculate percentage change between two values."""
    if old_value == 0:
        return 0.0
    return ((new_value - old_value) / old_value) * 100


def format_large_number(num: int) -> str:
    """Format large numbers with suffixes (K, M, B)."""
    return humanize.intword(num)


def clamp(value: float, min_value: float, max_value: float) -> float:
    """Clamp value between min and max."""
    return max(min_value, min(value, max_value))


# ============================================
# Collection Utilities
# ============================================

def chunk_list(lst: List[T], chunk_size: int) -> List[List[T]]:
    """Split list into chunks of specified size."""
    return [lst[i : i + chunk_size] for i in range(0, len(lst), chunk_size)]


def flatten_list(nested_list: List[List[T]]) -> List[T]:
    """Flatten a nested list."""
    return [item for sublist in nested_list for item in sublist]


def unique_list(lst: List[T]) -> List[T]:
    """Remove duplicates from list while preserving order."""
    seen = set()
    result = []
    for item in lst:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def dict_get_nested(d: Dict, keys: List[str], default: Any = None) -> Any:
    """Get nested dictionary value using list of keys."""
    for key in keys:
        if isinstance(d, dict):
            d = d.get(key, default)
        else:
            return default
    return d


def merge_dicts(*dicts: Dict) -> Dict:
    """Merge multiple dictionaries."""
    result = {}
    for d in dicts:
        result.update(d)
    return result


# ============================================
# Async Utilities
# ============================================

async def run_with_timeout(
    coro: Callable,
    timeout: float,
    default: T = None,
) -> T:
    """Run coroutine with timeout, return default if timeout occurs."""
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        return default


async def gather_with_concurrency(
    tasks: List[Callable],
    max_concurrent: int = 10,
) -> List[Any]:
    """Run tasks with limited concurrency."""
    semaphore = asyncio.Semaphore(max_concurrent)
    
    async def limited_task(task):
        async with semaphore:
            return await task
    
    return await asyncio.gather(*[limited_task(t) for t in tasks])


def async_retry(
    max_attempts: int = 3,
    min_wait: float = 1,
    max_wait: float = 10,
    exceptions: tuple = (Exception,),
):
    """Decorator for async retry logic."""
    return retry(
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception_type(exceptions),
    )


# ============================================
# Data Validation
# ============================================

def is_valid_email(email: str) -> bool:
    """Validate email format."""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def is_valid_telegram_id(user_id: int) -> bool:
    """Validate Telegram user ID."""
    return 0 < user_id < 10**12


def is_valid_price(price: str) -> Optional[float]:
    """Parse and validate price string."""
    try:
        # Remove currency symbols and commas
        cleaned = re.sub(r"[^\d.]", "", price)
        return float(cleaned)
    except (ValueError, TypeError):
        return None


# ============================================
# Rate Limiting Helper
# ============================================

class RateLimiter:
    """Simple in-memory rate limiter."""
    
    def __init__(self, max_requests: int, period: float):
        self.max_requests = max_requests
        self.period = period
        self.requests: Dict[str, List[float]] = {}
    
    def is_allowed(self, key: str) -> bool:
        """Check if request is allowed for the given key."""
        now = asyncio.get_event_loop().time()
        
        if key not in self.requests:
            self.requests[key] = []
        
        # Remove old requests
        self.requests[key] = [
            t for t in self.requests[key] if now - t < self.period
        ]
        
        if len(self.requests[key]) < self.max_requests:
            self.requests[key].append(now)
            return True
        
        return False
    
    def reset(self, key: str) -> None:
        """Reset rate limit for a key."""
        self.requests.pop(key, None)


# ============================================
# Message Formatting
# ============================================

def format_telegram_message(
    title: str,
    content: Dict[str, Any],
    footer: str = None,
) -> str:
    """Format message for Telegram with Markdown."""
    lines = [f"*{title}*", ""]
    
    for key, value in content.items():
        lines.append(f"• *{key}:* {value}")
    
    if footer:
        lines.extend(["", f"_{footer}_"])
    
    return "\n".join(lines)


def format_discord_embed(
    title: str,
    description: str,
    fields: List[Dict[str, str]],
    color: int = 0x5865F2,
) -> Dict[str, Any]:
    """Format message for Discord webhook embed."""
    return {
        "embeds": [
            {
                "title": title,
                "description": description,
                "color": color,
                "fields": [
                    {"name": f["name"], "value": f["value"], "inline": f.get("inline", True)}
                    for f in fields
                ],
                "timestamp": utc_now().isoformat(),
            }
        ]
    }


def format_html_email(
    title: str,
    content: str,
    action_url: str = None,
    action_text: str = None,
) -> str:
    """Format HTML email content."""
    template = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: #4F46E5; color: white; padding: 20px; text-align: center; }}
            .content {{ padding: 20px; background: #f9f9f9; }}
            .button {{ display: inline-block; padding: 12px 24px; background: #4F46E5; 
                       color: white; text-decoration: none; border-radius: 4px; }}
            .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>{title}</h1>
            </div>
            <div class="content">
                {content}
                {"<p style='text-align: center;'><a class='button' href='" + action_url + "'>" + action_text + "</a></p>" if action_url else ""}
            </div>
            <div class="footer">
                <p>AutoFlow Bot - Automated Monitoring System</p>
            </div>
        </div>
    </body>
    </html>
    """
    return template
