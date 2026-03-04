from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pydantic import ValidationError

from jit.core.models import NormalizedVacancy
from jit.core.retry import run_with_retry


class HHSberHtmlConnector:
    source_name = "hh_sber_html"

    def __init__(
        self,
        *,
        base_url: str,
        employer_id: str,
        search_text: str,
        items_on_page: int,
        timeout_sec: int,
        retry_attempts: int,
        retry_initial_delay_sec: float,
        retry_backoff_factor: float,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.employer_id = employer_id
        self.search_text = search_text
        self.items_on_page = items_on_page
        self.timeout_sec = timeout_sec
        self.retry_attempts = retry_attempts
        self.retry_initial_delay_sec = retry_initial_delay_sec
        self.retry_backoff_factor = retry_backoff_factor

    def fetch(self) -> str:
        response = run_with_retry(
            action=lambda: requests.get(
                f"{self.base_url}/search/vacancy",
                params={
                    "employer_id": self.employer_id,
                    "text": self.search_text,
                    "items_on_page": self.items_on_page,
                },
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=self.timeout_sec,
            ),
            attempts=self.retry_attempts,
            initial_delay_sec=self.retry_initial_delay_sec,
            backoff_factor=self.retry_backoff_factor,
        )
        response.raise_for_status()
        return response.text

    def parse(self, html: str) -> tuple[list[NormalizedVacancy], int]:
        soup = BeautifulSoup(html, "html.parser")
        title_links = soup.select('[data-qa="serp-item__title"]')

        result: list[NormalizedVacancy] = []
        parse_errors = 0
        for link in title_links:
            title = link.get_text(" ", strip=True)
            href = link.get("href") or ""
            url = href.split("?")[0]

            card = link
            company = "Sber"
            location = None
            for _ in range(10):
                if card is None:
                    break
                employer_node = card.select_one('[data-qa="vacancy-serp__vacancy-employer"]')
                location_node = card.select_one('[data-qa="vacancy-serp__vacancy-address"]')
                if employer_node:
                    company = employer_node.get_text(" ", strip=True)
                if location_node:
                    location = location_node.get_text(" ", strip=True)
                if employer_node or location_node:
                    break
                card = card.parent

            external_id = None
            if "/vacancy/" in url:
                external_id = url.rsplit("/vacancy/", 1)[-1]
                external_id = external_id.split("/", 1)[0]

            raw_payload: dict[str, Any] = {
                "title": title,
                "href": href,
                "company": company,
                "location": location,
            }

            try:
                vacancy = NormalizedVacancy.model_validate(
                    {
                        "source": self.source_name,
                        "external_id": external_id,
                        "title": title,
                        "company": company,
                        "url": urljoin("https://hh.ru", url),
                        "location": location,
                        "published_at": None,
                        "raw_payload": raw_payload,
                    }
                )
            except ValidationError:
                parse_errors += 1
                continue
            result.append(vacancy)

        return result, parse_errors
