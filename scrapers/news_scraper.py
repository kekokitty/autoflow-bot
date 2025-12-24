"""
AutoFlow Bot - News Scraper
Scraper for news articles and RSS feeds
"""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

import feedparser
from bs4 import BeautifulSoup
from loguru import logger

from scrapers.base_scraper import ScrapedData, StaticScraper


@dataclass
class ArticleData:
    """Container for news article data."""
    title: str
    url: str
    source: str
    external_id: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = None
    image_url: Optional[str] = None
    categories: List[str] = field(default_factory=list)
    sentiment_score: Optional[float] = None  # -1 to 1
    
    def __post_init__(self):
        """Generate external ID if not provided."""
        if not self.external_id:
            unique_string = f"{self.title}_{self.url}"
            self.external_id = hashlib.md5(unique_string.encode()).hexdigest()[:16]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "external_id": self.external_id,
            "summary": self.summary,
            "content": self.content,
            "author": self.author,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "image_url": self.image_url,
            "categories": self.categories,
            "sentiment_score": self.sentiment_score,
        }
    
    def matches_keywords(self, keywords: List[str]) -> bool:
        """Check if article matches any of the keywords."""
        if not keywords:
            return True
        
        searchable = f"{self.title} {self.summary or ''} {self.content or ''} {' '.join(self.categories)}".lower()
        return any(kw.lower() in searchable for kw in keywords)


class NewsScraper(StaticScraper):
    """Scraper for news websites and RSS feeds."""
    
    # Popular RSS feeds
    RSS_FEEDS = {
        "hackernews": "https://hnrss.org/frontpage",
        "techcrunch": "https://techcrunch.com/feed/",
        "theverge": "https://www.theverge.com/rss/index.xml",
        "arstechnica": "https://feeds.arstechnica.com/arstechnica/index",
        "bbc_tech": "http://feeds.bbci.co.uk/news/technology/rss.xml",
        "bbc_world": "http://feeds.bbci.co.uk/news/world/rss.xml",
        "reuters": "https://www.reutersagency.com/feed/",
        "nytimes": "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
        "wired": "https://www.wired.com/feed/rss",
        "reddit_tech": "https://www.reddit.com/r/technology/.rss",
        "reddit_programming": "https://www.reddit.com/r/programming/.rss",
    }
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._sentiment_words = self._load_sentiment_words()
    
    def _load_sentiment_words(self) -> Dict[str, List[str]]:
        """Load basic sentiment word lists."""
        return {
            "positive": [
                "good", "great", "excellent", "amazing", "wonderful", "fantastic",
                "breakthrough", "success", "win", "growth", "improve", "positive",
                "profit", "gain", "surge", "soar", "boost", "advance", "innovation",
                "optimistic", "bullish", "upgrade", "outperform", "record",
            ],
            "negative": [
                "bad", "poor", "terrible", "awful", "fail", "loss", "crash", "drop",
                "decline", "fall", "negative", "warning", "risk", "concern", "fear",
                "crisis", "problem", "issue", "threat", "danger", "pessimistic",
                "bearish", "downgrade", "underperform", "recession", "layoff",
            ],
        }
    
    async def scrape_rss(
        self,
        feed_url: str,
        keywords: Optional[List[str]] = None,
        max_items: int = 50,
    ) -> ScrapedData:
        """Scrape articles from RSS feed."""
        try:
            html = await self.fetch(feed_url)
            feed = feedparser.parse(html)
            
            source = feed.feed.get("title", "Unknown")
            articles: List[ArticleData] = []
            
            for entry in feed.entries[:max_items]:
                try:
                    # Parse published date
                    published_at = None
                    if hasattr(entry, "published_parsed") and entry.published_parsed:
                        published_at = datetime(*entry.published_parsed[:6])
                    elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                        published_at = datetime(*entry.updated_parsed[:6])
                    
                    # Extract image URL
                    image_url = None
                    if hasattr(entry, "media_content") and entry.media_content:
                        image_url = entry.media_content[0].get("url")
                    elif hasattr(entry, "enclosures") and entry.enclosures:
                        for enc in entry.enclosures:
                            if enc.get("type", "").startswith("image"):
                                image_url = enc.get("href")
                                break
                    
                    # Extract categories
                    categories = []
                    if hasattr(entry, "tags"):
                        categories = [tag.get("term", "") for tag in entry.tags if tag.get("term")]
                    
                    # Clean summary
                    summary = entry.get("summary", "")
                    if summary:
                        soup = BeautifulSoup(summary, "lxml")
                        summary = soup.get_text()[:500]
                    
                    article = ArticleData(
                        title=entry.get("title", ""),
                        url=entry.get("link", ""),
                        source=source,
                        summary=summary,
                        author=entry.get("author"),
                        published_at=published_at,
                        image_url=image_url,
                        categories=categories,
                    )
                    
                    # Calculate sentiment
                    article.sentiment_score = self._calculate_sentiment(
                        f"{article.title} {article.summary}"
                    )
                    
                    # Filter by keywords if provided
                    if keywords and not article.matches_keywords(keywords):
                        continue
                    
                    articles.append(article)
                    
                except Exception as e:
                    logger.warning(f"Error parsing RSS entry: {e}")
                    continue
            
            return ScrapedData(
                url=feed_url,
                success=True,
                data={
                    "articles": [a.to_dict() for a in articles],
                    "count": len(articles),
                    "source": source,
                    "feed_url": feed_url,
                },
            )
            
        except Exception as e:
            logger.error(f"Error scraping RSS feed {feed_url}: {e}")
            return ScrapedData(url=feed_url, success=False, error=str(e))
    
    async def scrape_multiple_feeds(
        self,
        feed_names: List[str],
        keywords: Optional[List[str]] = None,
        max_items_per_feed: int = 20,
    ) -> ScrapedData:
        """Scrape articles from multiple RSS feeds."""
        all_articles: List[ArticleData] = []
        errors = []
        
        for feed_name in feed_names:
            feed_url = self.RSS_FEEDS.get(feed_name)
            if not feed_url:
                errors.append(f"Unknown feed: {feed_name}")
                continue
            
            result = await self.scrape_rss(
                feed_url,
                keywords=keywords,
                max_items=max_items_per_feed,
            )
            
            if result.success:
                articles = [ArticleData(**a) for a in result.data.get("articles", [])]
                all_articles.extend(articles)
            else:
                errors.append(f"{feed_name}: {result.error}")
        
        # Sort by published date (newest first)
        all_articles.sort(
            key=lambda a: a.published_at or datetime.min,
            reverse=True,
        )
        
        return ScrapedData(
            url="multiple",
            success=len(all_articles) > 0,
            data={
                "articles": [a.to_dict() for a in all_articles],
                "count": len(all_articles),
                "sources": feed_names,
                "errors": errors,
            },
        )
    
    async def scrape(self, url: str, **kwargs) -> ScrapedData:
        """Scrape article content from URL."""
        try:
            html = await self.fetch(url)
            soup = self.get_soup(html)
            
            # Extract article data
            title = self._extract_title(soup)
            content = self._extract_content(soup)
            author = self._extract_author(soup)
            published_at = self._extract_date(soup)
            image_url = self._extract_image(soup)
            
            article = ArticleData(
                title=title,
                url=url,
                source=self._extract_domain(url),
                content=content,
                author=author,
                published_at=published_at,
                image_url=image_url,
            )
            
            # Calculate sentiment
            article.sentiment_score = self._calculate_sentiment(
                f"{article.title} {article.content}"
            )
            
            return ScrapedData(
                url=url,
                success=True,
                data=article.to_dict(),
            )
            
        except Exception as e:
            logger.error(f"Error scraping article {url}: {e}")
            return ScrapedData(url=url, success=False, error=str(e))
    
    async def parse(self, page, **kwargs) -> Dict[str, Any]:
        """Parse article content (not used for static scraper)."""
        return {}
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract article title."""
        # Try various selectors
        selectors = [
            "h1.article-title",
            "h1.post-title",
            "h1.entry-title",
            "[itemprop='headline']",
            "article h1",
            "h1",
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                return elem.get_text().strip()
        
        # Fallback to meta title
        meta_title = soup.find("meta", property="og:title")
        if meta_title:
            return meta_title.get("content", "")
        
        return soup.title.get_text() if soup.title else ""
    
    def _extract_content(self, soup: BeautifulSoup) -> str:
        """Extract article content."""
        # Try various selectors for article body
        selectors = [
            "article .content",
            "article .post-content",
            "article .entry-content",
            "[itemprop='articleBody']",
            ".article-body",
            ".post-body",
            "article p",
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            if elements:
                content = " ".join(elem.get_text() for elem in elements)
                return content.strip()[:5000]  # Limit content length
        
        return ""
    
    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract article author."""
        selectors = [
            "[itemprop='author']",
            ".author",
            ".byline",
            "[rel='author']",
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                return elem.get_text().strip()
        
        # Try meta tag
        meta_author = soup.find("meta", {"name": "author"})
        if meta_author:
            return meta_author.get("content")
        
        return None
    
    def _extract_date(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract article published date."""
        # Try various meta tags and elements
        date_selectors = [
            {"tag": "meta", "attrs": {"property": "article:published_time"}},
            {"tag": "meta", "attrs": {"name": "publication_date"}},
            {"tag": "time", "attrs": {"itemprop": "datePublished"}},
            {"tag": "time", "attrs": {}},
        ]
        
        for sel in date_selectors:
            elem = soup.find(sel["tag"], attrs=sel["attrs"])
            if elem:
                date_str = elem.get("content") or elem.get("datetime") or elem.get_text()
                if date_str:
                    try:
                        from dateutil import parser
                        return parser.parse(date_str)
                    except Exception:
                        continue
        
        return None
    
    def _extract_image(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract main article image."""
        # Try OpenGraph image first
        og_image = soup.find("meta", property="og:image")
        if og_image:
            return og_image.get("content")
        
        # Try article image
        selectors = [
            "article img.featured",
            "article img:first-of-type",
            ".post-thumbnail img",
            ".entry-image img",
        ]
        
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                return elem.get("src") or elem.get("data-src")
        
        return None
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return parsed.netloc
    
    def _calculate_sentiment(self, text: str) -> float:
        """Calculate basic sentiment score (-1 to 1)."""
        if not text:
            return 0.0
        
        text_lower = text.lower()
        words = text_lower.split()
        
        positive_count = sum(1 for word in words if word in self._sentiment_words["positive"])
        negative_count = sum(1 for word in words if word in self._sentiment_words["negative"])
        
        total = positive_count + negative_count
        if total == 0:
            return 0.0
        
        score = (positive_count - negative_count) / total
        return round(score, 2)
    
    def get_available_feeds(self) -> List[str]:
        """Get list of available RSS feed names."""
        return list(self.RSS_FEEDS.keys())
    
    async def search_news_api(
        self,
        query: str,
        api_key: str,
        sources: Optional[List[str]] = None,
        language: str = "en",
        max_results: int = 50,
    ) -> ScrapedData:
        """Search news using News API."""
        import httpx
        
        try:
            params = {
                "q": query,
                "apiKey": api_key,
                "language": language,
                "pageSize": max_results,
            }
            
            if sources:
                params["sources"] = ",".join(sources)
            
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://newsapi.org/v2/everything",
                    params=params,
                )
                response.raise_for_status()
                data = response.json()
            
            articles = []
            for item in data.get("articles", []):
                published_at = None
                if item.get("publishedAt"):
                    try:
                        from dateutil import parser
                        published_at = parser.parse(item["publishedAt"])
                    except Exception:
                        pass
                
                article = ArticleData(
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    source=item.get("source", {}).get("name", ""),
                    summary=item.get("description"),
                    content=item.get("content"),
                    author=item.get("author"),
                    published_at=published_at,
                    image_url=item.get("urlToImage"),
                )
                
                article.sentiment_score = self._calculate_sentiment(
                    f"{article.title} {article.summary}"
                )
                
                articles.append(article)
            
            return ScrapedData(
                url="newsapi.org",
                success=True,
                data={
                    "articles": [a.to_dict() for a in articles],
                    "count": len(articles),
                    "total_results": data.get("totalResults", 0),
                },
            )
            
        except Exception as e:
            logger.error(f"Error searching News API: {e}")
            return ScrapedData(url="newsapi.org", success=False, error=str(e))
