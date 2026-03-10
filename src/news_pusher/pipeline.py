from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json

from .classifier import classify_topic, detect_author_content_type, detect_content_type
from .config import Config
from .fetcher import fetch_source
from .formatter import format_markdown, format_missing_authors_markdown, format_telegram
from .insight import build_why_it_matters
from .models import NewsItem
from .notifier import send_telegram
from .ranker import dedupe_items, merge_similar_items, score_item
from .state import load_seen, save_seen
from .summarizer import generate_brief
from .translator import translate_to_zh


PRIORITY_AUTHOR_MIN_ITEMS = 3


def _translate_selected(items: list[NewsItem], config: Config) -> None:
    for item in items:
        try:
            item.translated_title = translate_to_zh(item.title)
        except Exception:
            item.translated_title = item.title

        try:
            translated_summary = translate_to_zh(item.summary[:800]) if item.summary else item.summary
        except Exception:
            translated_summary = item.summary

        item.translated_summary = translated_summary
        item.topic = classify_topic(item)
        item.content_type = detect_content_type(item)
        item.author_content_type = detect_author_content_type(item)

        if config.openai_api_key:
            try:
                brief = generate_brief(
                    api_key=config.openai_api_key,
                    model=config.openai_model,
                    title=item.translated_title or item.title,
                    summary=translated_summary or item.summary,
                    source_name=item.source_name,
                )
                item.translated_summary = brief.get("summary_zh") or item.translated_summary
                item.why_it_matters = brief.get("angle_zh") or build_why_it_matters(item)
                continue
            except Exception:
                pass

        item.why_it_matters = build_why_it_matters(item)


def _is_recent(item: NewsItem, recent_days: int) -> bool:
    if item.published_at is None:
        return False
    cutoff = datetime.now(timezone.utc) - timedelta(days=recent_days)
    return item.published_at >= cutoff


def _should_keep_item(item: NewsItem, config: Config, source_mode: str) -> bool:
    if item.published_at is not None:
        return _is_recent(item, config.recent_days)
    if source_mode == "html" and not config.allow_html_without_dates:
        return False
    return False


def _select_balanced(items: list[NewsItem], max_items: int) -> list[NewsItem]:
    author_items = [item for item in items if item.matched_authors]
    author_ids = {item.fingerprint for item in author_items}
    ai_items = [item for item in items if item.category == "ai" and item.fingerprint not in author_ids]
    finance_items = [item for item in items if item.category == "finance" and item.fingerprint not in author_ids]
    other_items = [item for item in items if item.category not in {"ai", "finance"} and item.fingerprint not in author_ids]

    selected: list[NewsItem] = []

    if author_items:
        author_quota = min(max(PRIORITY_AUTHOR_MIN_ITEMS, max_items // 3), len(author_items), max_items)
        selected.extend(author_items[:author_quota])
    else:
        author_quota = 0

    remaining = max_items - len(selected)
    if remaining <= 0:
        return selected[:max_items]

    target_each = max(1, remaining // 2)
    selected.extend(ai_items[:target_each])
    selected.extend(finance_items[:target_each])

    if len(selected) < max_items:
        leftovers = ai_items[target_each:] + finance_items[target_each:] + author_items[author_quota:] + other_items
        selected.extend(leftovers[: max_items - len(selected)])

    return selected[:max_items]


def run_pipeline(config: Config) -> tuple[list[NewsItem], Path]:
    seen = load_seen(config.state_path)
    all_items: list[NewsItem] = []

    for source in config.sources:
        if not source.enabled:
            continue
        try:
            source_items = fetch_source(source)
        except Exception as exc:
            print(f"Skip source {source.name}: {exc}")
            continue

        for item in source_items:
            if not _should_keep_item(item, config, source.mode):
                continue
            scored = score_item(item, config.positive_keywords, config.negative_keywords, config.tracked_authors)
            if scored.score >= config.min_score and scored.fingerprint not in seen:
                all_items.append(scored)

    filtered = dedupe_items(all_items)
    for item in filtered:
        item.topic = classify_topic(item)
    merged = merge_similar_items(filtered)
    merged.sort(
        key=lambda item: (
            len(item.matched_authors),
            item.score,
            item.published_at.timestamp() if item.published_at else 0,
        ),
        reverse=True,
    )
    selected = _select_balanced(merged, config.max_items)
    _translate_selected(selected, config)

    config.output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = config.output_dir / "latest_brief.md"
    json_path = config.output_dir / "latest_brief.json"
    missing_authors_path = config.output_dir / "missing_authors.md"
    markdown_path.write_text(format_markdown(selected, config.tracked_authors), encoding="utf-8")
    missing_authors_path.write_text(format_missing_authors_markdown(selected, config.tracked_authors), encoding="utf-8")
    json_path.write_text(
        json.dumps(
            [
                {
                    **asdict(item),
                    "published_at": item.published_at.isoformat() if item.published_at else None,
                }
                for item in selected
            ],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    if selected and config.telegram_bot_token and config.telegram_chat_id:
        send_telegram(
            bot_token=config.telegram_bot_token,
            chat_id=config.telegram_chat_id,
            text=format_telegram(selected, config.tracked_authors),
        )

    updated_seen = seen | {item.fingerprint for item in selected}
    save_seen(config.state_path, updated_seen)
    return selected, markdown_path
