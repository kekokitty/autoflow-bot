"""
AutoFlow Bot - E-commerce Scraper
Scraper for e-commerce product price monitoring
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup
from loguru import logger
from playwright.async_api import Page

from scrapers.base_scraper import BaseScraper, ScrapedData


@dataclass
class ProductData:
    """Container for product data."""
    title: str
    price: float
    original_price: Optional[float] = None
    currency: str = "USD"
    availability: str = "unknown"
    rating: Optional[float] = None
    review_count: Optional[int] = None
    seller: Optional[str] = None
    image_url: Optional[str] = None
    
    @property
    def discount_percentage(self) -> Optional[float]:
        """Calculate discount percentage if original price exists."""
        if self.original_price and self.original_price > self.price:
            return ((self.original_price - self.price) / self.original_price) * 100
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "title": self.title,
            "price": self.price,
            "original_price": self.original_price,
            "currency": self.currency,
            "availability": self.availability,
            "rating": self.rating,
            "review_count": self.review_count,
            "seller": self.seller,
            "image_url": self.image_url,
            "discount_percentage": self.discount_percentage,
        }


class EcommerceScraper(BaseScraper):
    """Scraper for e-commerce websites."""
    
    # Site-specific selectors
    SITE_CONFIGS = {
        "amazon": {
            "title": "#productTitle, #title, .product-title-word-break",
            "price": ".priceToPay .a-offscreen, .a-price .a-offscreen, #corePrice_feature_div .a-offscreen, #corePriceDisplay_desktop_feature_div .a-offscreen, .apexPriceToPay .a-offscreen, #priceblock_ourprice, #priceblock_dealprice, .a-price-whole, #tp_price_block_total_price_ww .a-offscreen, .reinventPricePriceToPayMargin .a-offscreen",
            "original_price": ".a-text-price .a-offscreen, #priceblock_ourprice_row .a-text-strike, .basisPrice .a-offscreen",
            "availability": "#availability span, #outOfStock, #availability_feature_div span",
            "rating": "#acrPopover, .a-icon-star, #averageCustomerReviews .a-icon-star",
            "review_count": "#acrCustomerReviewText, #averageCustomerReviews_feature_div span",
            "image": "#landingImage, #imgBlkFront, #main-image",
            "wait_selector": "#productTitle, #title",
        },
        "ebay": {
            "title": ".x-item-title__mainTitle span",
            "price": ".x-price-primary span, .x-bin-price__content span",
            "original_price": ".x-original-price span",
            "availability": ".d-quantity__availability span",
            "rating": ".x-star-rating span",
            "review_count": ".ux-seller-section__item--seller a span",
            "image": ".ux-image-carousel-item img",
            "wait_selector": ".x-item-title__mainTitle",
        },
        "walmart": {
            "title": "[itemprop='name']",
            "price": "[itemprop='price'], .price-characteristic",
            "original_price": ".was-line-through span",
            "availability": "[data-automation='product-availability']",
            "rating": ".rating-number",
            "review_count": ".review-count",
            "image": "[data-testid='hero-image-container'] img",
            "wait_selector": "[itemprop='name']",
        },
        "default": {
            "title": "h1, .product-title, .product-name, [itemprop='name']",
            "price": ".price, .product-price, [itemprop='price'], .current-price",
            "original_price": ".original-price, .was-price, .list-price",
            "availability": ".availability, .stock-status, [itemprop='availability']",
            "rating": ".rating, .star-rating, [itemprop='ratingValue']",
            "review_count": ".review-count, .reviews-count",
            "image": ".product-image img, [itemprop='image']",
            "wait_selector": "h1",
        },
    }
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    def detect_site(self, url: str) -> str:
        """Detect e-commerce site from URL."""
        url_lower = url.lower()
        
        if "amazon" in url_lower:
            return "amazon"
        elif "ebay" in url_lower:
            return "ebay"
        elif "walmart" in url_lower:
            return "walmart"
        else:
            return "default"
    
    def get_selectors(self, url: str) -> Dict[str, str]:
        """Get selectors for the detected site."""
        site = self.detect_site(url)
        return self.SITE_CONFIGS.get(site, self.SITE_CONFIGS["default"])
    
    async def scrape(self, url: str, **kwargs) -> ScrapedData:
        """Scrape product data from e-commerce URL."""
        page = None
        try:
            page = await self.get_page()
            selectors = self.get_selectors(url)
            
            # Navigate to product page
            await self.navigate(
                page,
                url,
                wait_selector=selectors.get("wait_selector"),
            )
            
            # Simulate human behavior
            await self.human_scroll(page)
            
            # Parse product data
            data = await self.parse(page, selectors=selectors)
            
            # Take screenshot for debugging
            screenshot = await self.take_screenshot(page) if kwargs.get("screenshot") else None
            
            return ScrapedData(
                url=url,
                success=True,
                data=data,
                screenshot=screenshot,
            )
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return ScrapedData(
                url=url,
                success=False,
                error=str(e),
            )
        finally:
            if page:
                await page.close()
    
    async def parse(self, page: Page, **kwargs) -> Dict[str, Any]:
        """Parse product data from page."""
        selectors = kwargs.get("selectors", self.SITE_CONFIGS["default"])
        html = await page.content()
        soup = BeautifulSoup(html, "lxml")
        
        # Extract title
        title = await self._extract_text(page, selectors["title"])
        
        # Extract price
        price_text = await self._extract_text(page, selectors["price"])
        price = self.extract_price(price_text) if price_text else None
        
        # Extract original price
        original_price_text = await self._extract_text(page, selectors["original_price"])
        original_price = self.extract_price(original_price_text) if original_price_text else None
        
        # Extract availability
        availability = await self._extract_text(page, selectors["availability"])
        availability = self._parse_availability(availability)
        
        # Extract rating
        rating_text = await self._extract_text(page, selectors["rating"])
        rating = self._parse_rating(rating_text)
        
        # Extract review count
        review_text = await self._extract_text(page, selectors["review_count"])
        review_count = self._parse_review_count(review_text)
        
        # Extract image URL
        image_url = await self._extract_attribute(page, selectors["image"], "src")
        
        # Detect currency from price text
        currency = self._detect_currency(price_text)
        
        product = ProductData(
            title=title or "Unknown Product",
            price=price or 0.0,
            original_price=original_price,
            currency=currency,
            availability=availability,
            rating=rating,
            review_count=review_count,
            image_url=image_url,
        )
        
        return product.to_dict()
    
    async def _extract_text(self, page: Page, selector: str) -> Optional[str]:
        """Extract text content from selector."""
        try:
            # Try multiple selectors separated by comma
            for sel in selector.split(","):
                sel = sel.strip()
                element = await page.query_selector(sel)
                if element:
                    text = await element.text_content()
                    if text:
                        return text.strip()
        except Exception:
            pass
        return None
    
    async def _extract_attribute(
        self,
        page: Page,
        selector: str,
        attribute: str,
    ) -> Optional[str]:
        """Extract attribute from selector."""
        try:
            for sel in selector.split(","):
                sel = sel.strip()
                element = await page.query_selector(sel)
                if element:
                    value = await element.get_attribute(attribute)
                    if value:
                        return value
        except Exception:
            pass
        return None
    
    def _parse_availability(self, text: Optional[str]) -> str:
        """Parse availability status from text."""
        if not text:
            return "unknown"
        
        text_lower = text.lower()
        
        if any(word in text_lower for word in ["in stock", "available", "ships"]):
            return "in_stock"
        elif any(word in text_lower for word in ["out of stock", "unavailable", "sold out"]):
            return "out_of_stock"
        elif "limited" in text_lower:
            return "limited"
        elif "pre-order" in text_lower or "preorder" in text_lower:
            return "preorder"
        
        return "unknown"
    
    def _parse_rating(self, text: Optional[str]) -> Optional[float]:
        """Parse rating from text."""
        if not text:
            return None
        
        # Look for patterns like "4.5 out of 5" or "4.5/5" or just "4.5"
        patterns = [
            r"(\d+\.?\d*)\s*out\s*of\s*(\d+)",
            r"(\d+\.?\d*)\s*/\s*(\d+)",
            r"(\d+\.?\d*)\s*stars?",
            r"(\d+\.?\d*)",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    rating = float(match.group(1))
                    # Normalize to 5-star scale if needed
                    if rating > 5:
                        rating = rating / 2  # Assume 10-point scale
                    return round(rating, 1)
                except ValueError:
                    continue
        
        return None
    
    def _parse_review_count(self, text: Optional[str]) -> Optional[int]:
        """Parse review count from text."""
        if not text:
            return None
        
        # Remove commas and look for numbers
        text = text.replace(",", "")
        match = re.search(r"(\d+)", text)
        
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass
        
        return None
    
    def _detect_currency(self, text: Optional[str]) -> str:
        """Detect currency from price text."""
        if not text:
            return "USD"
        
        currency_symbols = {
            "$": "USD",
            "€": "EUR",
            "£": "GBP",
            "¥": "JPY",
            "₹": "INR",
            "₺": "TRY",
            "R$": "BRL",
            "C$": "CAD",
            "A$": "AUD",
        }
        
        for symbol, currency in currency_symbols.items():
            if symbol in text:
                return currency
        
        return "USD"
    
    async def compare_prices(
        self,
        urls: List[str],
        product_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Compare prices across multiple e-commerce sites."""
        results = await self.scrape_multiple(urls)
        
        valid_results = [r for r in results if r.success and r.data.get("price")]
        
        if not valid_results:
            return {
                "product_name": product_name,
                "results": [],
                "best_price": None,
                "best_url": None,
            }
        
        # Sort by price
        sorted_results = sorted(valid_results, key=lambda x: x.data["price"])
        
        return {
            "product_name": product_name or sorted_results[0].data.get("title"),
            "results": [r.to_dict() for r in sorted_results],
            "best_price": sorted_results[0].data["price"],
            "best_url": sorted_results[0].url,
            "price_range": {
                "min": sorted_results[0].data["price"],
                "max": sorted_results[-1].data["price"],
            },
        }
    
    def check_price_threshold(
        self,
        current_price: float,
        previous_price: float,
        threshold_percentage: float,
    ) -> Dict[str, Any]:
        """Check if price change exceeds threshold."""
        if previous_price == 0:
            return {
                "triggered": False,
                "change_percentage": 0,
                "direction": "unchanged",
            }
        
        change_percentage = ((current_price - previous_price) / previous_price) * 100
        abs_change = abs(change_percentage)
        
        return {
            "triggered": abs_change >= threshold_percentage,
            "change_percentage": round(change_percentage, 2),
            "direction": "up" if change_percentage > 0 else "down" if change_percentage < 0 else "unchanged",
            "current_price": current_price,
            "previous_price": previous_price,
            "savings": round(previous_price - current_price, 2) if current_price < previous_price else 0,
        }
