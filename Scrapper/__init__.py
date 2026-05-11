from .base import BaseScraper, RequestsBaseScraper, SeleniumBaseScraper
from .requests_scrapers import WebScraperFrontale, WebScrapperBologna
from .selenium_scrapers import WebScraperValencia, WebScrapperMilano

WebScraperMilano = WebScrapperMilano
WebScraperBologna = WebScrapperBologna
BolognaScrapper = WebScrapperBologna

__all__ = [
    "BaseScraper",
    "RequestsBaseScraper",
    "SeleniumBaseScraper",
    "WebScraperValencia",
    "WebScrapperMilano",
    "WebScraperMilano",
    "WebScraperFrontale",
    "WebScrapperBologna",
    "WebScraperBologna",
    "BolognaScrapper",
]