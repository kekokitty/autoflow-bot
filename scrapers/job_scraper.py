"""
AutoFlow Bot - Job Scraper
Scraper for job board monitoring
"""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup
from loguru import logger
from playwright.async_api import Page

from scrapers.base_scraper import BaseScraper, ScrapedData, StaticScraper


@dataclass
class JobData:
    """Container for job posting data."""
    title: str
    company: str
    location: str
    url: str
    source: str
    external_id: Optional[str] = None
    salary: Optional[str] = None
    description: Optional[str] = None
    posted_at: Optional[datetime] = None
    job_type: Optional[str] = None  # full-time, part-time, contract
    experience_level: Optional[str] = None  # entry, mid, senior
    remote: bool = False
    tags: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Generate external ID if not provided."""
        if not self.external_id:
            unique_string = f"{self.title}_{self.company}_{self.url}"
            self.external_id = hashlib.md5(unique_string.encode()).hexdigest()[:16]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "url": self.url,
            "source": self.source,
            "external_id": self.external_id,
            "salary": self.salary,
            "description": self.description,
            "posted_at": self.posted_at.isoformat() if self.posted_at else None,
            "job_type": self.job_type,
            "experience_level": self.experience_level,
            "remote": self.remote,
            "tags": self.tags,
        }
    
    def matches_keywords(self, keywords: List[str]) -> bool:
        """Check if job matches any of the keywords."""
        if not keywords:
            return True
        
        searchable = f"{self.title} {self.company} {self.description or ''} {' '.join(self.tags)}".lower()
        return any(kw.lower() in searchable for kw in keywords)


class JobScraper(BaseScraper):
    """Scraper for job boards."""
    
    # Site-specific configurations
    SITE_CONFIGS = {
        "linkedin": {
            "search_url": "https://www.linkedin.com/jobs/search/?keywords={keywords}&location={location}",
            "job_card": ".jobs-search__results-list li",
            "title": ".base-search-card__title",
            "company": ".base-search-card__subtitle",
            "location": ".job-search-card__location",
            "link": ".base-card__full-link",
            "date": "time",
            "wait_selector": ".jobs-search__results-list",
        },
        "indeed": {
            "search_url": "https://www.indeed.com/jobs?q={keywords}&l={location}",
            "job_card": ".job_seen_beacon",
            "title": ".jobTitle a span",
            "company": ".companyName",
            "location": ".companyLocation",
            "link": ".jobTitle a",
            "salary": ".salary-snippet-container",
            "date": ".date",
            "wait_selector": ".job_seen_beacon",
        },
        "glassdoor": {
            "search_url": "https://www.glassdoor.com/Job/jobs.htm?sc.keyword={keywords}&locT=C&locId={location_id}",
            "job_card": "[data-test='jobListing']",
            "title": "[data-test='job-title']",
            "company": "[data-test='employer-short-name']",
            "location": "[data-test='emp-location']",
            "link": "[data-test='job-title']",
            "salary": "[data-test='detailSalary']",
            "wait_selector": "[data-test='jobListing']",
        },
        "remoteok": {
            "search_url": "https://remoteok.com/remote-{keywords}-jobs",
            "job_card": ".job",
            "title": "[itemprop='title']",
            "company": "[itemprop='name']",
            "location": ".location",
            "link": "a.preventLink",
            "salary": ".salary",
            "tags": ".tag",
            "wait_selector": ".job",
        },
    }
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    async def search_jobs(
        self,
        keywords: List[str],
        location: str = "",
        source: str = "linkedin",
        max_results: int = 20,
        remote_only: bool = False,
    ) -> ScrapedData:
        """Search for jobs on a specific job board."""
        page = None
        try:
            config = self.SITE_CONFIGS.get(source)
            if not config:
                return ScrapedData(
                    url="",
                    success=False,
                    error=f"Unsupported job source: {source}",
                )
            
            # Build search URL
            keywords_str = "+".join(keywords)
            if remote_only and source != "remoteok":
                keywords_str += "+remote"
            
            url = config["search_url"].format(
                keywords=keywords_str,
                location=location.replace(" ", "+"),
                location_id="",  # For Glassdoor
            )
            
            page = await self.get_page()
            await self.navigate(page, url, wait_selector=config.get("wait_selector"))
            
            # Scroll to load more jobs
            await self.human_scroll(page)
            
            # Parse jobs
            jobs = await self.parse(
                page,
                config=config,
                source=source,
                max_results=max_results,
            )
            
            return ScrapedData(
                url=url,
                success=True,
                data={
                    "jobs": [job.to_dict() for job in jobs],
                    "count": len(jobs),
                    "source": source,
                    "keywords": keywords,
                    "location": location,
                },
            )
            
        except Exception as e:
            logger.error(f"Error searching jobs: {e}")
            return ScrapedData(
                url="",
                success=False,
                error=str(e),
            )
        finally:
            if page:
                await page.close()
    
    async def parse(self, page: Page, **kwargs) -> List[JobData]:
        """Parse job listings from page."""
        config = kwargs.get("config", {})
        source = kwargs.get("source", "unknown")
        max_results = kwargs.get("max_results", 20)
        
        jobs: List[JobData] = []
        html = await page.content()
        soup = BeautifulSoup(html, "lxml")
        
        job_cards = soup.select(config.get("job_card", ".job"))[:max_results]
        
        for card in job_cards:
            try:
                # Extract basic info
                title_elem = card.select_one(config.get("title", ".title"))
                company_elem = card.select_one(config.get("company", ".company"))
                location_elem = card.select_one(config.get("location", ".location"))
                link_elem = card.select_one(config.get("link", "a"))
                
                if not title_elem or not link_elem:
                    continue
                
                title = self.extract_text(title_elem.get_text())
                company = self.extract_text(company_elem.get_text()) if company_elem else "Unknown"
                location = self.extract_text(location_elem.get_text()) if location_elem else ""
                
                # Get URL
                link = link_elem.get("href", "")
                if not link.startswith("http"):
                    # Handle relative URLs based on source
                    base_urls = {
                        "linkedin": "https://www.linkedin.com",
                        "indeed": "https://www.indeed.com",
                        "glassdoor": "https://www.glassdoor.com",
                        "remoteok": "https://remoteok.com",
                    }
                    link = base_urls.get(source, "") + link
                
                # Extract optional fields
                salary = None
                if config.get("salary"):
                    salary_elem = card.select_one(config["salary"])
                    if salary_elem:
                        salary = self.extract_text(salary_elem.get_text())
                
                # Extract tags
                tags = []
                if config.get("tags"):
                    tag_elems = card.select(config["tags"])
                    tags = [self.extract_text(t.get_text()) for t in tag_elems]
                
                # Check if remote
                remote = self._is_remote(location, title, tags)
                
                # Parse experience level
                experience_level = self._parse_experience_level(title)
                
                # Parse job type
                job_type = self._parse_job_type(title, tags)
                
                job = JobData(
                    title=title,
                    company=company,
                    location=location,
                    url=link,
                    source=source,
                    salary=salary,
                    remote=remote,
                    tags=tags,
                    experience_level=experience_level,
                    job_type=job_type,
                )
                
                jobs.append(job)
                
            except Exception as e:
                logger.warning(f"Error parsing job card: {e}")
                continue
        
        return jobs
    
    async def scrape(self, url: str, **kwargs) -> ScrapedData:
        """Scrape individual job posting."""
        page = None
        try:
            page = await self.get_page()
            await self.navigate(page, url)
            
            html = await page.content()
            soup = BeautifulSoup(html, "lxml")
            
            # Try to extract job details
            title = self._find_text(soup, ["h1", ".job-title", "[data-test='job-title']"])
            company = self._find_text(soup, [".company-name", "[data-test='employer']"])
            description = self._find_text(soup, [".job-description", "[data-test='description']", ".description"])
            
            return ScrapedData(
                url=url,
                success=True,
                data={
                    "title": title,
                    "company": company,
                    "description": description,
                },
            )
            
        except Exception as e:
            return ScrapedData(url=url, success=False, error=str(e))
        finally:
            if page:
                await page.close()
    
    def _find_text(self, soup: BeautifulSoup, selectors: List[str]) -> Optional[str]:
        """Find text from multiple possible selectors."""
        for selector in selectors:
            elem = soup.select_one(selector)
            if elem:
                return self.extract_text(elem.get_text())
        return None
    
    def _is_remote(self, location: str, title: str, tags: List[str]) -> bool:
        """Determine if job is remote."""
        remote_keywords = ["remote", "work from home", "wfh", "anywhere", "distributed"]
        searchable = f"{location} {title} {' '.join(tags)}".lower()
        return any(kw in searchable for kw in remote_keywords)
    
    def _parse_experience_level(self, title: str) -> Optional[str]:
        """Parse experience level from title."""
        title_lower = title.lower()
        
        if any(word in title_lower for word in ["senior", "sr.", "lead", "principal", "staff"]):
            return "senior"
        elif any(word in title_lower for word in ["junior", "jr.", "entry", "associate"]):
            return "entry"
        elif any(word in title_lower for word in ["mid", "intermediate"]):
            return "mid"
        
        return None
    
    def _parse_job_type(self, title: str, tags: List[str]) -> Optional[str]:
        """Parse job type from title and tags."""
        searchable = f"{title} {' '.join(tags)}".lower()
        
        if "contract" in searchable or "contractor" in searchable:
            return "contract"
        elif "part-time" in searchable or "part time" in searchable:
            return "part_time"
        elif "intern" in searchable:
            return "internship"
        elif "freelance" in searchable:
            return "freelance"
        
        return "full_time"
    
    def filter_jobs(
        self,
        jobs: List[JobData],
        keywords: Optional[List[str]] = None,
        location: Optional[str] = None,
        remote_only: bool = False,
        experience_levels: Optional[List[str]] = None,
        min_salary: Optional[int] = None,
    ) -> List[JobData]:
        """Filter jobs based on criteria."""
        filtered = []
        
        for job in jobs:
            # Keyword filter
            if keywords and not job.matches_keywords(keywords):
                continue
            
            # Location filter
            if location and location.lower() not in job.location.lower():
                if not job.remote:
                    continue
            
            # Remote filter
            if remote_only and not job.remote:
                continue
            
            # Experience level filter
            if experience_levels and job.experience_level not in experience_levels:
                continue
            
            # Salary filter (basic implementation)
            if min_salary and job.salary:
                salary_value = self._parse_salary(job.salary)
                if salary_value and salary_value < min_salary:
                    continue
            
            filtered.append(job)
        
        return filtered
    
    def _parse_salary(self, salary_str: str) -> Optional[int]:
        """Parse salary string to get minimum value."""
        # Remove non-numeric characters except for range indicators
        numbers = re.findall(r"[\d,]+[kK]?", salary_str)
        
        if not numbers:
            return None
        
        # Parse first number (minimum)
        num_str = numbers[0].replace(",", "")
        
        try:
            if num_str.lower().endswith("k"):
                return int(float(num_str[:-1]) * 1000)
            return int(float(num_str))
        except ValueError:
            return None


class RSSJobScraper(StaticScraper):
    """Scraper for RSS job feeds."""
    
    async def scrape_rss_feed(
        self,
        feed_url: str,
        keywords: Optional[List[str]] = None,
    ) -> ScrapedData:
        """Scrape jobs from RSS feed."""
        import feedparser
        
        try:
            html = await self.fetch(feed_url)
            feed = feedparser.parse(html)
            
            jobs = []
            for entry in feed.entries:
                job = JobData(
                    title=entry.get("title", ""),
                    company=entry.get("author", "Unknown"),
                    location="",
                    url=entry.get("link", ""),
                    source="rss",
                    description=entry.get("summary", ""),
                )
                
                # Filter by keywords if provided
                if keywords and not job.matches_keywords(keywords):
                    continue
                
                jobs.append(job)
            
            return ScrapedData(
                url=feed_url,
                success=True,
                data={
                    "jobs": [job.to_dict() for job in jobs],
                    "count": len(jobs),
                    "source": "rss",
                },
            )
            
        except Exception as e:
            return ScrapedData(url=feed_url, success=False, error=str(e))
