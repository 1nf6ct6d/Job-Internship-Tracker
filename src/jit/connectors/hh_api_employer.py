from typing import Any

import requests
from pydantic import ValidationError

from jit.core.models import NormalizedVacancy
from jit.core.retry import run_with_retry


class HHApiEmployerConnector:
    def __init__(
        self,
        *,
        source_name: str,
        base_url: str,
        employer_id: str,
        per_page: int,
        max_pages: int,
        search_text: str,
        timeout_sec: int,
        retry_attempts: int,
        retry_initial_delay_sec: float,
        retry_backoff_factor: float,
    ) -> None:
        self.source_name = source_name
        self.base_url = base_url.rstrip("/")
        self.employer_id = employer_id
        self.per_page = per_page
        self.max_pages = max_pages
        self.search_text = search_text
        self.timeout_sec = timeout_sec
        self.retry_attempts = retry_attempts
        self.retry_initial_delay_sec = retry_initial_delay_sec
        self.retry_backoff_factor = retry_backoff_factor

    def fetch(self) -> list[dict[str, Any]]:
        all_items: list[dict[str, Any]] = []

        for page in range(self.max_pages):
            def _do_request() -> requests.Response:
                return requests.get(
                    f"{self.base_url}/vacancies",
                    params={
                        "employer_id": self.employer_id,
                        "per_page": self.per_page,
                        "page": page,
                        "order_by": "publication_time",
                        "text": self.search_text,
                    },
                    timeout=self.timeout_sec,
                )

            response = run_with_retry(
                action=_do_request,
                attempts=self.retry_attempts,
                initial_delay_sec=self.retry_initial_delay_sec,
                backoff_factor=self.retry_backoff_factor,
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items", [])
            if not items:
                break
            all_items.extend(items)

            total_pages = payload.get("pages", 1)
            if page + 1 >= total_pages:
                break

        return all_items

    def parse(self, items: list[dict[str, Any]]) -> tuple[list[NormalizedVacancy], int]:
        result: list[NormalizedVacancy] = []
        parse_errors = 0
        for item in items:
            try:
                vacancy = NormalizedVacancy.model_validate(
                    {
                        "source": self.source_name,
                        "external_id": str(item.get("id")) if item.get("id") is not None else None,
                        "title": item.get("name", ""),
                        "company": (item.get("employer") or {}).get("name", "Unknown"),
                        "url": item.get("alternate_url", ""),
                        "location": (item.get("area") or {}).get("name"),
                        "published_at": item.get("published_at"),
                        "raw_payload": item,
                    }
                )
            except ValidationError:
                parse_errors += 1
                continue
            result.append(vacancy)
        return result, parse_errors

