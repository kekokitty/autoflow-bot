"""
AutoFlow Bot - Base Scraper
Abstract base class for all scrapers
"""

import asyncio
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from fake_useragent import UserAgent
from loguru import logger
from playwright.async_api import Browser, BrowserContext, Page, async_playwright
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings


@dataclass
class ScrapedData:
    """Container for scraped data."""
    url: str
    success: bool
    data: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    screenshot: Optional[bytes] = None
    html: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "url": self.url,
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "timestamp": self.timestamp.isoformat(),
        }


class BaseScraper(ABC):
    """Abstract base class for scrapers."""
    
    def __init__(
        self,
        use_playwright: bool = True,
        headless: bool = True,
        proxy: Optional[str] = None,
    ):
        self.use_playwright = use_playwright
        self.headless = headless
        self.proxy = proxy or settings.proxy_url
        self.user_agent = UserAgent()
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._playwright = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
    
    async def start(self) -> None:
        """Start the browser."""
        if self.use_playwright and not self._browser:
            self._playwright = await async_playwright().start()
            
            launch_options = {
                "headless": self.headless,
            }
            
            if self.proxy:
                launch_options["proxy"] = {"server": self.proxy}
            
            self._browser = await self._playwright.chromium.launch(**launch_options)
            self._context = await self._browser.new_context(
                user_agent=self.user_agent.random,
                viewport={"width": 1920, "height": 1080},
                locale="tr-TR",  # Use Turkish locale for Amazon TR compatibility
            )
            
            # Add stealth scripts to avoid detection
            await self._context.add_init_script("""
                // Overwrite the 'webdriver' property
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined,
                });
                
                // Overwrite the 'plugins' property
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5],
                });
                
                // Overwrite the 'languages' property - include Turkish
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['tr-TR', 'tr', 'en-US', 'en'],
                });
                
                // Hide automation indicators
                delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
                delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
                delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
            """)
            
            logger.debug("Browser started successfully")
    
    async def close(self) -> None:
        """Close the browser."""
        if self._context:
            await self._context.close()
            self._context = None
        
        if self._browser:
            await self._browser.close()
            self._browser = None
        
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None
        
        logger.debug("Browser closed")
    
    async def get_page(self) -> Page:
        """Get a new browser page."""
        if not self._context:
            await self.start()
        
        page = await self._context.new_page()
        
        # Set random user agent for each page
        await page.set_extra_http_headers({
            "User-Agent": self.user_agent.random,
            "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
        })
        
        return page
    
    async def random_delay(
        self,
        min_seconds: Optional[float] = None,
        max_seconds: Optional[float] = None,
    ) -> None:
        """Add random delay to avoid detection."""
        min_s = min_seconds or settings.scrape_delay_min
        max_s = max_seconds or settings.scrape_delay_max
        delay = random.uniform(min_s, max_s)
        await asyncio.sleep(delay)
    
    async def human_scroll(self, page: Page) -> None:
        """Simulate human-like scrolling."""
        # Scroll down slowly
        for _ in range(random.randint(2, 5)):
            await page.evaluate(f"window.scrollBy(0, {random.randint(100, 300)})")
            await asyncio.sleep(random.uniform(0.3, 0.7))
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def navigate(
        self,
        page: Page,
        url: str,
        wait_selector: Optional[str] = None,
        timeout: int = 30000,
    ) -> None:
        """Navigate to URL with retry logic."""
        logger.debug(f"Navigating to {url}")
        
        await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
        
        if wait_selector:
            await page.wait_for_selector(wait_selector, timeout=timeout)
        
        # Random delay after page load
        await self.random_delay(0.5, 1.5)
    
    async def take_screenshot(self, page: Page) -> bytes:
        """Take a screenshot of the page."""
        return await page.screenshot(full_page=True)
    
    async def get_html(self, page: Page) -> str:
        """Get page HTML content."""
        return await page.content()
    
    @abstractmethod
    async def scrape(self, url: str, **kwargs) -> ScrapedData:
        """Scrape data from URL. Must be implemented by subclasses."""
        pass
    
    @abstractmethod
    async def parse(self, page: Page, **kwargs) -> Dict[str, Any]:
        """Parse page content. Must be implemented by subclasses."""
        pass
    
    async def scrape_multiple(
        self,
        urls: List[str],
        max_concurrent: int = 3,
        **kwargs,
    ) -> List[ScrapedData]:
        """Scrape multiple URLs with concurrency limit."""
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def limited_scrape(url: str) -> ScrapedData:
            async with semaphore:
                await self.random_delay()
                return await self.scrape(url, **kwargs)
        
        tasks = [limited_scrape(url) for url in urls]
        return await asyncio.gather(*tasks)
    
    def extract_price(self, text: str) -> Optional[float]:
        """Extract price from text. Handles US (1,234.56) and European/Turkish (1.234,56) formats."""
        import re
        
        # Remove currency symbols (TL, $, €, etc.) and extra whitespace
        cleaned = re.sub(r"[TL₺$€£¥\s]", "", text, flags=re.IGNORECASE)
        
        # Detect format: European/Turkish format has comma as decimal separator
        # 1.234,56 = European/Turkish
        # 1,234.56 = US/English
        
        if "," in cleaned and "." in cleaned:
            # Find positions to determine format
            last_comma = cleaned.rfind(",")
            last_period = cleaned.rfind(".")
            
            if last_comma > last_period:
                # European/Turkish format: 1.234,56 -> 1234.56
                cleaned = cleaned.replace(".", "").replace(",", ".")
            else:
                # US format: 1,234.56 -> 1234.56
                cleaned = cleaned.replace(",", "")
        elif "," in cleaned:
            # Could be European decimal (12,34) or US thousands (1,234)
            # If there are 3 digits after comma, it's likely US thousands
            parts = cleaned.split(",")
            if len(parts) == 2 and len(parts[1]) == 3:
                # US thousands format: 1,234 -> 1234
                cleaned = cleaned.replace(",", "")
            else:
                # European decimal: 12,34 -> 12.34
                cleaned = cleaned.replace(",", ".")
        # If only periods, it's already in correct format
        
        try:
            return float(cleaned)
        except ValueError:
            return None
    
    def extract_text(self, element: Any) -> str:
        """Extract and clean text from element."""
        if element is None:
            return ""
        
        text = element.strip()
        # Remove extra whitespace
        text = " ".join(text.split())
        return text


class StaticScraper(BaseScraper):
    """Scraper for static websites using BeautifulSoup."""
    
    def __init__(self, **kwargs):
        super().__init__(use_playwright=False, **kwargs)
        self._session = None
    
    async def start(self) -> None:
        """Start HTTP session."""
        import httpx
        
        self._session = httpx.AsyncClient(
            headers={
                "User-Agent": self.user_agent.random,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
            timeout=settings.scrape_timeout,
            follow_redirects=True,
        )
    
    async def close(self) -> None:
        """Close HTTP session."""
        if self._session:
            await self._session.aclose()
            self._session = None
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def fetch(self, url: str) -> str:
        """Fetch HTML content from URL."""
        if not self._session:
            await self.start()
        
        response = await self._session.get(url)
        response.raise_for_status()
        return response.text
    
    def get_soup(self, html: str):
        """Get BeautifulSoup object from HTML."""
        from bs4 import BeautifulSoup
        return BeautifulSoup(html, "lxml")
