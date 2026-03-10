from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from .config import KeywordRule, TrackedAuthor
from .models import NewsItem


def _contains_keyword(text: str, keyword: str) -> bool:
    return keyword.lower() in text.lower()


def score_item(
    item: NewsItem,
    positive_rules: list[KeywordRule],
    negative_rules: list[KeywordRule],
    tracked_authors: list[TrackedAuthor],
) -> NewsItem:
    score = 0
    reasons: list[str] = []
    matched_authors: list[str] = []
    haystack = f"{item.title} {item.summary} {item.source_name} {item.link}".lower()

    for rule in positive_rules:
        if _contains_keyword(haystack, rule.keyword):
            score += rule.weight
            reasons.append(f"+{rule.weight} {rule.keyword}")

    for rule in negative_rules:
        if _contains_keyword(haystack, rule.keyword):
            score -= rule.weight
            reasons.append(f"-{rule.weight} {rule.keyword}")

    for author in tracked_authors:
        if _contains_keyword(haystack, author.name):
            score += author.weight
            reasons.append(f"+{author.weight} author:{author.name}")
            matched_authors.append(author.name)

    if item.published_at:
        age = datetime.now(timezone.utc) - item.published_at
        if age <= timedelta(hours=6):
            score += 3
            reasons.append("+3 fresh_6h")
        elif age <= timedelta(hours=24):
            score += 1
            reasons.append("+1 fresh_24h")

    if len(item.summary) > 80:
        score += 1
        reasons.append("+1 detailed_summary")

    item.score = score
    item.reasons = reasons
    item.matched_authors = matched_authors
    return item


def dedupe_items(items: list[NewsItem]) -> list[NewsItem]:
    seen: dict[str, NewsItem] = {}
    for item in items:
        normalized_title = re.sub(r"\s+", " ", item.title.strip().lower())
        existing = seen.get(normalized_title)
        if existing is None or item.score > existing.score:
            seen[normalized_title] = item
    return list(seen.values())


def merge_similar_items(items: list[NewsItem]) -> list[NewsItem]:
    merged: list[NewsItem] = []
    consumed: set[int] = set()

    def title_tokens(value: str) -> set[str]:
        tokens = re.findall(r"[a-zA-Z0-9]+", value.lower())
        return {token for token in tokens if len(token) >= 4}

    for idx, item in enumerate(items):
        if idx in consumed:
            continue
        base = item
        base.related_links = [base.link]
        base.related_sources = [base.source_name]
        base_tokens = title_tokens(base.title)
        for jdx in range(idx + 1, len(items)):
            if jdx in consumed:
                continue
            candidate = items[jdx]
            if candidate.topic != base.topic:
                continue
            overlap = len(base_tokens & title_tokens(candidate.title))
            if overlap < 2:
                continue
            consumed.add(jdx)
            if candidate.score > base.score:
                base, candidate = candidate, base
                base_tokens = title_tokens(base.title)
            for link in [candidate.link, *candidate.related_links]:
                if link not in base.related_links:
                    base.related_links.append(link)
            for source in [candidate.source_name, *candidate.related_sources]:
                if source not in base.related_sources:
                    base.related_sources.append(source)
            for author in candidate.matched_authors:
                if author not in base.matched_authors:
                    base.matched_authors.append(author)
        merged.append(base)
    return merged
