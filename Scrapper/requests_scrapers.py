from __future__ import annotations

import re
from typing import List, Optional, Sequence
from urllib.parse import urljoin

import pandas as pd
import requests

from .base import RequestsBaseScraper


class WebScraperFrontale(RequestsBaseScraper):
    """Scraper utilities for frontale.de based on HTTP requests."""

    def __init__(
        self,
        user_agent: str,
        timeout: int = 15,
        max_retries: int = 3,
        retry_delay: int = 2,
    ) -> None:
        super().__init__(
            headers={"User-Agent": user_agent},
            timeout=timeout,
            max_retries=max_retries,
            retry_delay=retry_delay,
        )

    def get_request(self, url: str) -> Optional[requests.Response]:
        response = super().get_request(url)
        if response is not None:
            print("Acceso a la pagina exitoso!")
        return response

    def get_exhibitor_name(self, response: Optional[requests.Response]) -> Optional[str]:
        if response is None:
            return None

        title = re.search(r"<title>(.*?)</title>", response.text, re.IGNORECASE)
        if title is None:
            return None

        title_parts = [part.strip() for part in title.group(1).split("|")]
        return title_parts[1] if len(title_parts) > 1 else title_parts[0]

    def extract_https_links(self, texto: str) -> List[str]:
        regex_https = re.compile(r"https://[^\s\"'<>]+")
        enlaces_https = regex_https.findall(texto)
        return [
            enlace
            for enlace in enlaces_https
            if enlace.startswith("https://www.frontale.de/en/exhibitors-products/")
        ]


class WebScrapperBologna(RequestsBaseScraper):
    def __init__(
        self,
        base_url: str,
        catalog_path: str = "/catalogo-e-novita/catalogo-espositori-2024/11384.html",
        detail_pattern: str = r'/catalogo-e-novita/catalogo-espositori-2024/dettaglio-espositore/11385\.html\?[^\"]*',
        countries: Optional[Sequence[str]] = None,
        timeout: int = 15,
        max_retries: int = 3,
        retry_delay: int = 2,
    ) -> None:
        super().__init__(
            timeout=timeout,
            max_retries=max_retries,
            retry_delay=retry_delay,
        )
        self.base_url = base_url.rstrip("/")
        self.catalog_path = catalog_path
        self.detail_pattern = detail_pattern
        self.countries = list(countries) if countries is not None else [
            "ITALY",
            "SPAIN",
            "CHINA",
            "CROATIA",
            "KOSOVO",
            "FRANCE",
            "JORDAN",
            "HUNGARY",
        ]

    def extract_exhibitor_name(self, html_content: str) -> str:
        soup = self.make_soup(html_content)

        for selector in (".exhibitor-name", "#exhibitor-name", "h1", "h2", "h3"):
            element = soup.select_one(selector)
            if element is None:
                continue

            text = element.get_text(" ", strip=True).replace("Expositor:", "").strip()
            if text:
                return text

        match = re.search(r"Expositor:\s*<[^>]*>(.*?)<", html_content, re.IGNORECASE)
        if match is None:
            return ""

        return self.make_soup(match.group(1)).get_text(" ", strip=True)

    def find_country(self, html_content: str) -> str:
        html_upper = (html_content or "").upper()
        for country in self.countries:
            if country in html_upper:
                return country
        return "NA"

    def scrape_exhibitors(
        self, output_path: str = "feria-bologna-leads.csv"
    ) -> pd.DataFrame:
        initial_url = urljoin(f"{self.base_url}/", self.catalog_path.lstrip("/"))
        html_content = self.fetch_html(initial_url)
        matching_urls = self.find_matching_urls(html_content, self.detail_pattern)

        self.clear_records()
        seen_urls = set()

        for url_suffix in matching_urls:
            full_url = urljoin(f"{self.base_url}/", url_suffix.lstrip("/"))
            if full_url in seen_urls:
                continue

            seen_urls.add(full_url)
            detail_html = self.fetch_html(full_url)
            self.records.append(
                {
                    "Expo": self.extract_exhibitor_name(detail_html),
                    "Country": self.find_country(detail_html),
                    "Email": self.extract_email(detail_html),
                }
            )

        self.write(output_path, file_format="csv")
        self.close()
        return self.pandas_df