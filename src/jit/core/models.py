import hashlib
from datetime import datetime, timezone
from typing import Any

from dateutil import parser
from pydantic import BaseModel, Field, field_validator, model_validator


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NormalizedVacancy(BaseModel):
    source: str
    external_id: str | None = None
    title: str
    company: str
    url: str
    location: str | None = None
    published_at: datetime | None = None
    raw_payload: dict[str, Any] | str
    first_seen_at: datetime = Field(default_factory=_utc_now)
    fingerprint: str | None = None

    @field_validator("source", "title", "company", "url", mode="before")
    @classmethod
    def clean_required_text(cls, value: object) -> str:
        if not isinstance(value, str):
            raise TypeError("must be a string")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    @field_validator("external_id", "location", mode="before")
    @classmethod
    def clean_optional_text(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            return str(value)
        cleaned = value.strip()
        return cleaned or None

    @field_validator("published_at", mode="before")
    @classmethod
    def parse_published_at(cls, value: object) -> datetime | None:
        if value is None or value == "":
            return None
        if isinstance(value, datetime):
            return value.astimezone(timezone.utc)
        if isinstance(value, str):
            dt = parser.parse(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        raise TypeError("published_at must be datetime, string, or null")

    @model_validator(mode="after")
    def ensure_fingerprint(self) -> "NormalizedVacancy":
        if not self.fingerprint:
            self.fingerprint = self.compute_fingerprint(
                source=self.source,
                external_id=self.external_id,
                title=self.title,
                company=self.company,
                url=self.url,
                published_at=self.published_at,
            )
        return self

    @staticmethod
    def compute_fingerprint(
        *,
        source: str,
        external_id: str | None,
        title: str,
        company: str,
        url: str,
        published_at: datetime | None,
    ) -> str:
        # If source has stable external_id, use it as strongest dedupe key.
        primary = external_id or ""
        published = published_at.isoformat(timespec="seconds") if published_at else ""
        base = "|".join([source, primary, title, company, url, published])
        return hashlib.sha256(base.encode("utf-8")).hexdigest()

    def to_storage_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "external_id": self.external_id,
            "fingerprint": self.fingerprint,
            "title": self.title,
            "company": self.company,
            "url": self.url,
            "location": self.location,
            "published_at": self.published_at.isoformat(timespec="seconds") if self.published_at else None,
            "raw_payload": self.raw_payload,
            "first_seen_at": self.first_seen_at.astimezone(timezone.utc).isoformat(timespec="seconds"),
        }
