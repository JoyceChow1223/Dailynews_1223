from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class NewsItem:
    title: str
    link: str
    summary: str
    source_name: str
    category: str
    published_at: datetime | None = None
    score: int = 0
    reasons: list[str] = field(default_factory=list)
    translated_title: str | None = None
    translated_summary: str | None = None
    why_it_matters: str | None = None
    matched_authors: list[str] = field(default_factory=list)
    topic: str | None = None
    content_type: str | None = None
    author_content_type: str | None = None
    related_links: list[str] = field(default_factory=list)
    related_sources: list[str] = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        return f"{self.title.strip().lower()}::{self.link.strip().lower()}"
