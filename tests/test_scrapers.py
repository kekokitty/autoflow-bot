"""
AutoFlow Bot - Scraper Tests
Test web scraping functionality
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from scrapers.ecommerce_scraper import EcommerceScraper, ProductData
from scrapers.job_scraper import JobScraper, JobData
from scrapers.news_scraper import NewsScraper, ArticleData


class TestEcommerceScraper:
    """Tests for e-commerce price scraper."""
    
    @pytest.fixture
    def scraper(self):
        """Create scraper instance."""
        return EcommerceScraper()
    
    @pytest.mark.asyncio
    async def test_parse_amazon_product(self, scraper):
        """Test parsing Amazon product page."""
        html = """
        <html>
            <span id="productTitle">Test Product Name</span>
            <span class="a-price-whole">99</span>
            <span class="a-price-fraction">99</span>
            <span id="acrCustomerReviewText">1,234 ratings</span>
            <span class="a-icon-alt">4.5 out of 5 stars</span>
        </html>
        """
        
        result = scraper._parse_amazon(html)
        
        assert result is not None
        assert result.title == "Test Product Name"
        assert result.price == 99.99
    
    @pytest.mark.asyncio
    async def test_extract_price(self, scraper):
        """Test price extraction from various formats."""
        test_cases = [
            ("$99.99", 99.99),
            ("$1,234.56", 1234.56),
            ("€ 49.99", 49.99),
            ("Price: $199.00", 199.00),
            ("invalid", None),
        ]
        
        for text, expected in test_cases:
            result = scraper._extract_price(text)
            assert result == expected, f"Failed for '{text}'"
    
    @pytest.mark.asyncio
    async def test_detect_site(self, scraper):
        """Test site detection from URL."""
        test_urls = [
            ("https://www.amazon.com/dp/B123", "amazon"),
            ("https://www.ebay.com/itm/123", "ebay"),
            ("https://www.walmart.com/ip/456", "walmart"),
            ("https://example.com/product", None),
        ]
        
        for url, expected in test_urls:
            result = scraper._detect_site(url)
            assert result == expected, f"Failed for '{url}'"


class TestJobScraper:
    """Tests for job posting scraper."""
    
    @pytest.fixture
    def scraper(self):
        """Create scraper instance."""
        return JobScraper()
    
    def test_parse_job_data(self, scraper):
        """Test job data parsing."""
        raw_data = {
            "title": "Senior Python Developer",
            "company": "Tech Corp",
            "location": "Remote",
            "salary": "$150,000 - $200,000",
            "url": "https://example.com/job/123",
            "posted_date": "2024-01-15",
        }
        
        job = JobData(**raw_data)
        
        assert job.title == "Senior Python Developer"
        assert job.company == "Tech Corp"
        assert job.location == "Remote"
    
    def test_keyword_matching(self, scraper):
        """Test keyword matching in job listings."""
        job_text = "Looking for Python developer with FastAPI experience"
        keywords = ["python", "fastapi", "django"]
        
        matches = scraper._match_keywords(job_text, keywords)
        
        assert "python" in matches
        assert "fastapi" in matches
        assert "django" not in matches


class TestNewsScraper:
    """Tests for news/RSS scraper."""
    
    @pytest.fixture
    def scraper(self):
        """Create scraper instance."""
        return NewsScraper()
    
    def test_parse_rss_entry(self, scraper):
        """Test RSS entry parsing."""
        entry = {
            "title": "Breaking: Tech News",
            "link": "https://example.com/news/1",
            "summary": "Important tech news summary...",
            "published": "Mon, 15 Jan 2024 10:00:00 GMT",
        }
        
        article = scraper._parse_entry(entry, "tech-news")
        
        assert article.title == "Breaking: Tech News"
        assert article.url == "https://example.com/news/1"
        assert article.source == "tech-news"
    
    def test_calculate_sentiment(self, scraper):
        """Test basic sentiment calculation."""
        positive_text = "Great amazing wonderful excellent product"
        negative_text = "Terrible awful bad horrible disaster"
        neutral_text = "The product was delivered on time"
        
        pos_score = scraper._calculate_sentiment(positive_text)
        neg_score = scraper._calculate_sentiment(negative_text)
        neu_score = scraper._calculate_sentiment(neutral_text)
        
        assert pos_score > 0
        assert neg_score < 0
        assert -0.5 < neu_score < 0.5
    
    def test_filter_by_keywords(self, scraper):
        """Test filtering articles by keywords."""
        articles = [
            ArticleData(title="Python Tutorial", url="url1", source="tech"),
            ArticleData(title="JavaScript Guide", url="url2", source="tech"),
            ArticleData(title="Python vs JavaScript", url="url3", source="tech"),
        ]
        
        filtered = scraper._filter_by_keywords(articles, ["python"])
        
        assert len(filtered) == 2
        assert all("python" in a.title.lower() for a in filtered)
