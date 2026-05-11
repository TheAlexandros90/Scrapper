from __future__ import annotations

import re
import time
from abc import ABC
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None  # type: ignore[assignment]

try:
    from selenium import webdriver
    from selenium.common.exceptions import TimeoutException, WebDriverException
    from selenium.webdriver.support.ui import WebDriverWait
except ImportError:
    webdriver = None  # type: ignore[assignment]
    TimeoutException = Exception  # type: ignore[assignment]
    WebDriverException = Exception  # type: ignore[assignment]
    WebDriverWait = None  # type: ignore[assignment]


class BaseScraper(ABC):
    """Common utilities shared by all scrapers."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []

    def clear_records(self) -> None:
        self.records = []

    @property
    def pandas_df(self) -> pd.DataFrame:
        return pd.DataFrame(self.records)

    @property
    def scrap_dict(self) -> Dict[str, List[Any]]:
        return self.pandas_df.to_dict(orient="list")

    def write(self, output_path: str, file_format: str = "csv") -> None:
        if file_format == "csv":
            self.pandas_df.to_csv(output_path, index=False)
            return

        if file_format == "excel":
            self.pandas_df.to_excel(output_path, index=False)
            return

        raise ValueError("file_format must be 'csv' or 'excel'")

    @staticmethod
    def _ensure_bs4_available() -> None:
        if BeautifulSoup is None:
            raise ImportError(
                "beautifulsoup4 no esta instalado. Instala la dependencia con: pip install beautifulsoup4"
            )

    @staticmethod
    def make_soup(html_content: str) -> Any:
        BaseScraper._ensure_bs4_available()
        return BeautifulSoup(html_content or "", "html.parser")

    @staticmethod
    def extract_email(html_content: str) -> str:
        email_pattern = r"mailto:([^\s\"'<>?]+)"
        email_match = re.search(email_pattern, html_content or "", re.IGNORECASE)
        return email_match.group(1).strip() if email_match else ""

    @staticmethod
    def find_matching_urls(html_content: str, pattern: str) -> List[str]:
        return re.findall(pattern, html_content or "", re.IGNORECASE)


class RequestsBaseScraper(BaseScraper):
    """Shared HTTP client logic for scrapers based on requests."""

    def __init__(
        self,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 15,
        max_retries: int = 3,
        retry_delay: int = 2,
    ) -> None:
        super().__init__()
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.session = requests.Session()
        self.session.headers.update(headers or {})

    def get_request(self, url: str) -> Optional[requests.Response]:
        last_error: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.session.get(url, timeout=self.timeout)
                response.raise_for_status()
                return response
            except requests.RequestException as exc:
                last_error = exc
                print(
                    f"Intento {attempt}/{self.max_retries} fallido para {url}: {exc}"
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay)

        print(f"No se pudo acceder a {url}: {last_error}")
        return None

    def fetch_html(self, url: str) -> str:
        response = self.get_request(url)
        return response.text if response is not None else ""

    def close(self) -> None:
        self.session.close()


class SeleniumBaseScraper(BaseScraper):
    """Shared browser automation logic for scrapers that need JavaScript."""

    def __init__(
        self,
        load_delay: int = 0,
        wait_timeout: int = 15,
        max_retries: int = 3,
        retry_delay: int = 2,
        headless: bool = False,
    ) -> None:
        super().__init__()
        self.load_delay = load_delay
        self.wait_timeout = wait_timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.headless = headless
        self.driver: Any = None

    @staticmethod
    def _ensure_selenium_available() -> None:
        if webdriver is None or WebDriverWait is None:
            raise ImportError(
                "selenium no esta instalado. Instala la dependencia con: pip install selenium"
            )

    def _build_driver(self) -> Any:
        self._ensure_selenium_available()
        chrome_options = webdriver.ChromeOptions()
        chrome_options.add_argument("--enable-javascript")
        chrome_options.add_argument("--window-size=1920,1080")
        if self.headless:
            chrome_options.add_argument("--headless=new")
        return webdriver.Chrome(options=chrome_options)

    def _ensure_driver(self) -> Any:
        if self.driver is None:
            self.driver = self._build_driver()
        return self.driver

    def _wait_for_page_ready(
        self, driver: Any, wait_selector: Optional[str] = None
    ) -> None:
        self._ensure_selenium_available()
        wait = WebDriverWait(driver, self.wait_timeout)
        wait.until(
            lambda current_driver: current_driver.execute_script(
                "return document.readyState"
            )
            == "complete"
        )
        if wait_selector:
            wait.until(
                lambda current_driver: len(
                    current_driver.find_elements("css selector", wait_selector)
                )
                > 0
            )
        if self.load_delay > 0:
            time.sleep(self.load_delay)

    def fetch_html(self, url: str, wait_selector: Optional[str] = None) -> str:
        last_error: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            driver = self._ensure_driver()
            try:
                driver.get(url)
                self._wait_for_page_ready(driver, wait_selector=wait_selector)
                return driver.page_source
            except (TimeoutException, WebDriverException) as exc:
                last_error = exc
                print(
                    f"Intento {attempt}/{self.max_retries} fallido para {url}: {exc}"
                )
                self.close()
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay)

        raise RuntimeError(f"No se pudo cargar {url}") from last_error

    def close(self) -> None:
        if self.driver is not None:
            self.driver.quit()
            self.driver = None