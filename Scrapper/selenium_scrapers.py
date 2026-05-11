from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

import pandas as pd

from .base import SeleniumBaseScraper


class WebScraperValencia(SeleniumBaseScraper):
    def __init__(
        self,
        url: str,
        paths: List[str],
        fields_to_scrap: Dict[str, str],
        load_delay: int = 0,
        wait_timeout: int = 15,
        max_retries: int = 3,
        retry_delay: int = 2,
        headless: bool = False,
    ) -> None:
        super().__init__(
            load_delay=load_delay,
            wait_timeout=wait_timeout,
            max_retries=max_retries,
            retry_delay=retry_delay,
            headless=headless,
        )
        self.url = url
        self.paths = paths
        self.fields_to_scrap = fields_to_scrap

    def extract_info(self, html_content: str, reference: str) -> str:
        soup = self.make_soup(html_content)
        selector = reference.strip()
        element = None

        if selector.startswith("#"):
            element = soup.find(id=selector[1:])
        else:
            element = soup.select_one(selector)

        if element is None and selector and not selector.startswith((".", "#")):
            element = soup.find(class_=selector)
        if element is None and selector and not selector.startswith((".", "#")):
            element = soup.select_one(f".{selector}")

        return element.get_text(" ", strip=True) if element is not None else ""

    def run(self) -> pd.DataFrame:
        self.clear_records()

        try:
            for path in self.paths:
                full_url = self.url.format(path)
                html_content = self.fetch_html(full_url)
                record = {"URL": full_url}

                for field, reference in self.fields_to_scrap.items():
                    record[field] = self.extract_info(html_content, reference)

                record["email"] = self.extract_email(html_content)
                self.records.append(record)
                print(f"Scraping: {full_url}")
        finally:
            self.close()

        return self.pandas_df

    def write(self, output_path: str, file_format: str = "excel") -> None:
        super().write(output_path=output_path, file_format=file_format)


class WebScrapperMilano(SeleniumBaseScraper):
    """Scraper for exhibitor listings on Milano fair sites."""

    def __init__(
        self,
        base_url: str,
        paths: Optional[List[str]] = None,
        load_delay: int = 0,
        wait_timeout: int = 15,
        max_retries: int = 3,
        retry_delay: int = 2,
        headless: bool = False,
    ) -> None:
        super().__init__(
            load_delay=load_delay,
            wait_timeout=wait_timeout,
            max_retries=max_retries,
            retry_delay=retry_delay,
            headless=headless,
        )
        self.base_url = base_url.rstrip("/")
        self.paths = paths or []

    def _build_listing_urls(self) -> List[str]:
        if not self.paths:
            return [self.base_url]

        return [urljoin(f"{self.base_url}/", path) for path in self.paths]

    def _extract_exhibitors_info(self) -> Tuple[List[str], List[str]]:
        exhibitor_links: List[str] = []
        exhibitor_names: List[str] = []
        seen_urls = set()

        for listing_url in self._build_listing_urls():
            html_content = self.fetch_html(listing_url)
            soup = self.make_soup(html_content)

            for element in soup.find_all(class_="exhibitor-name"):
                anchor = element.find("a")
                if anchor is None or not anchor.get("href"):
                    continue

                full_url = urljoin(f"{self.base_url}/", anchor["href"])
                if full_url in seen_urls:
                    continue

                seen_urls.add(full_url)
                exhibitor_links.append(full_url)
                exhibitor_names.append(element.get_text(strip=True))

        return exhibitor_links, exhibitor_names

    def _extract_country(self, html_content: str) -> str:
        soup = self.make_soup(html_content)
        address = soup.find("div", class_="exhibitor-address")
        if address is None:
            return ""
        return address.get_text(" ", strip=True).split("/")[-1].strip()

    def _extract_sector_list(self, exhibitor_url: str) -> str:
        sectors_url = f"{exhibitor_url.rstrip('/')}/sectors".replace(
            "exhibitors", "exhibitor"
        )
        sector_html = self.fetch_html(sectors_url)
        soup = self.make_soup(sector_html)
        sectors = [
            element.get_text(" ", strip=True)
            for element in soup.select(".exp-sectors-title")
            if element.get_text(" ", strip=True)
        ]
        return ", ".join(sectors)

    def _extract_additional_info(
        self, exhibitor_links: List[str], exhibitor_names: List[str]
    ) -> List[Dict[str, str]]:
        records: List[Dict[str, str]] = []

        for exhibitor_name, exhibitor_url in zip(exhibitor_names, exhibitor_links):
            html_content = self.fetch_html(exhibitor_url)
            records.append(
                {
                    "Nombre": exhibitor_name,
                    "Mail": self.extract_email(html_content),
                    "Categoría": self._extract_sector_list(exhibitor_url),
                    "País": self._extract_country(html_content),
                }
            )

        return records

    def scrape_exhibitors(
        self, file_name: str = "scraping-Feria-Milan.csv"
    ) -> pd.DataFrame:
        try:
            exhibitor_links, exhibitor_names = self._extract_exhibitors_info()
            self.records = self._extract_additional_info(
                exhibitor_links, exhibitor_names
            )
        finally:
            self.close()

        self.write(file_name, file_format="csv")
        return self.pandas_df