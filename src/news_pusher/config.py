from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import os
from typing import Any


@dataclass(slots=True)
class Source:
    name: str
    url: str
    category: str
    mode: str = "rss"
    include_patterns: list[str] | None = None
    enabled: bool = True


@dataclass(slots=True)
class KeywordRule:
    keyword: str
    weight: int


@dataclass(slots=True)
class TrackedAuthor:
    name: str
    weight: int
    note: str | None = None
    search_hint: str | None = None
    homepage_url: str | None = None


@dataclass(slots=True)
class Config:
    sources: list[Source]
    positive_keywords: list[KeywordRule]
    negative_keywords: list[KeywordRule]
    tracked_authors: list[TrackedAuthor]
    max_items: int = 12
    min_score: int = 3
    recent_days: int = 7
    allow_html_without_dates: bool = False
    openai_api_key: str | None = None
    openai_model: str = "gpt-5-mini"
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    output_dir: Path = Path("output")
    state_path: Path = Path("data/seen_items.json")


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def load_config(config_path: str | os.PathLike[str] = "config/sources.json") -> Config:
    path = Path(config_path)
    raw = _load_json(path)
    sources = [Source(**item) for item in raw["sources"]]
    positive = [KeywordRule(**item) for item in raw["positive_keywords"]]
    negative = [KeywordRule(**item) for item in raw["negative_keywords"]]
    tracked_authors = [TrackedAuthor(**item) for item in raw.get("tracked_authors", [])]
    output_dir = Path(os.getenv("OUTPUT_DIR", raw.get("output_dir", "output")))
    state_path = Path(os.getenv("STATE_PATH", raw.get("state_path", "data/seen_items.json")))
    return Config(
        sources=sources,
        positive_keywords=positive,
        negative_keywords=negative,
        tracked_authors=tracked_authors,
        max_items=int(os.getenv("MAX_ITEMS", raw.get("max_items", 12))),
        min_score=int(os.getenv("MIN_SCORE", raw.get("min_score", 3))),
        recent_days=int(os.getenv("RECENT_DAYS", raw.get("recent_days", 7))),
        allow_html_without_dates=os.getenv("ALLOW_HTML_WITHOUT_DATES", str(raw.get("allow_html_without_dates", False))).lower() == "true",
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_model=os.getenv("OPENAI_MODEL", raw.get("openai_model", "gpt-5-mini")),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID"),
        output_dir=output_dir,
        state_path=state_path,
    )
