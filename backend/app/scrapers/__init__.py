from app.scrapers.base import BaseScraper
from app.scrapers.greenhouse import GreenhouseScraper
from app.scrapers.lever import LeverScraper
from app.scrapers.ashby import AshbyScraper
from app.scrapers.smartrecruiters import SmartRecruitersScraper
from app.scrapers.hackernews import HackerNewsScraper
from app.scrapers.arbeitnow import ArbeitnowScraper
from app.scrapers.adzuna import AdzunaScraper
from app.scrapers.rss import RssScraper
from app.scrapers.github_watch import GitHubWatchScraper
from app.scrapers.gemini_universal import GeminiUniversalScraper

SCRAPER_REGISTRY: dict[str, type[BaseScraper]] = {
    "gemini": GeminiUniversalScraper,
    "greenhouse": GreenhouseScraper,
    "lever": LeverScraper,
    "ashby": AshbyScraper,
    "smartrecruiters": SmartRecruitersScraper,
    "hackernews": HackerNewsScraper,
    "arbeitnow": ArbeitnowScraper,
    "adzuna": AdzunaScraper,
    "rss": RssScraper,
    "github": GitHubWatchScraper,
}


def get_scraper(adapter_name: str) -> BaseScraper | None:
    cls = SCRAPER_REGISTRY.get(adapter_name.lower())
    if not cls:
        return None
    return cls()
