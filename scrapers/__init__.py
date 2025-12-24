"""
AutoFlow Bot - Scrapers Module
"""

from scrapers.base_scraper import BaseScraper, ScrapedData, StaticScraper
from scrapers.ecommerce_scraper import EcommerceScraper, ProductData
from scrapers.job_scraper import JobData, JobScraper, RSSJobScraper
from scrapers.news_scraper import ArticleData, NewsScraper
from scrapers.stock_scraper import StockData, StockScraper

__all__ = [
    # Base
    "BaseScraper",
    "StaticScraper",
    "ScrapedData",
    # E-commerce
    "EcommerceScraper",
    "ProductData",
    # Jobs
    "JobScraper",
    "JobData",
    "RSSJobScraper",
    # News
    "NewsScraper",
    "ArticleData",
    # Stock/Crypto
    "StockScraper",
    "StockData",
]
