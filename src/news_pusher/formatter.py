from __future__ import annotations

from collections import OrderedDict
from datetime import datetime

from .config import TrackedAuthor
from .models import NewsItem


CATEGORY_LABELS = {
    "authors": "重点作者追踪",
    "ai": "AI / 科技",
    "finance": "财经 / 宏观",
}


def _group_by_topic(items: list[NewsItem]) -> OrderedDict[str, list[NewsItem]]:
    grouped: OrderedDict[str, list[NewsItem]] = OrderedDict()
    for item in items:
        label = item.topic or "其他"
        grouped.setdefault(label, []).append(item)
    return grouped


def _missing_authors(items: list[NewsItem], tracked_authors: list[TrackedAuthor]) -> list[TrackedAuthor]:
    matched = {name.lower() for item in items for name in item.matched_authors}
    return [author for author in tracked_authors if author.name.lower() not in matched]


def _format_item(index: int, item: NewsItem) -> list[str]:
    item_title = item.translated_title or item.title
    summary = item.translated_summary or item.summary or "暂无摘要。"
    published = item.published_at.strftime("%Y-%m-%d %H:%M UTC") if item.published_at else "未知时间"
    lines = [f"### {index}. {item_title}"]

    display_type = item.author_content_type or item.content_type or "新闻"
    meta_parts = [f"类型：{display_type}", f"主题：{item.topic or '其他'}", f"来源：{item.source_name}"]
    if item.matched_authors:
        names = "、".join(name.title() for name in item.matched_authors)
        meta_parts.append(f"作者：{names}")
    meta_parts.append(f"时间：{published}")
    lines.append(" | ".join(meta_parts))
    lines.append(f"导语：{item.translated_summary}")
    lines.append(f"看点：{item.why_it_matters or '值得持续跟踪后续影响。'}")
    if len(item.related_sources) > 1:
        lines.append(f"同题参考：{'、'.join(item.related_sources)}")
    lines.append(f"链接：{item.link}")
    lines.append("")
    return lines


def _format_grouped_section(title: str, items: list[NewsItem], start_index: int) -> tuple[list[str], int]:
    lines = [f"## {title}", ""]
    index = start_index
    if title == CATEGORY_LABELS["authors"]:
        author_groups: OrderedDict[str, list[NewsItem]] = OrderedDict()
        for item in items:
            label = item.author_content_type or "作者专栏"
            author_groups.setdefault(label, []).append(item)
        for subtype, subtype_items in author_groups.items():
            lines.append(f"### {subtype}")
            lines.append("")
            for item in subtype_items:
                lines.extend(_format_item(index, item))
                index += 1
        return lines, index

    for topic, topic_items in _group_by_topic(items).items():
        lines.append(f"### {topic}")
        lines.append("")
        for item in topic_items:
            lines.extend(_format_item(index, item))
            index += 1
    return lines, index


def format_missing_authors_markdown(items: list[NewsItem], tracked_authors: list[TrackedAuthor]) -> str:
    missing_authors = _missing_authors(items, tracked_authors)
    lines = ["# Missing Authors", ""]
    if not missing_authors:
        lines.append("今天所有重点作者都至少命中了一条内容。")
        lines.append("")
        return "\n".join(lines)

    lines.append("今天没有自动抓到这些重点作者的新内容，建议按下面方式补查：")
    lines.append("")
    for author in missing_authors:
        lines.append(f"## {author.name.title()}")
        if author.homepage_url:
            lines.append(f"- 作者主页: {author.homepage_url}")
        if author.search_hint:
            lines.append(f"- 推荐搜索词: `{author.search_hint}`")
        else:
            lines.append(f"- 推荐搜索词: `{author.name.title()} site:google.com`")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def format_markdown(items: list[NewsItem], tracked_authors: list[TrackedAuthor]) -> str:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    author_items = [item for item in items if item.matched_authors]
    author_ids = {item.fingerprint for item in author_items}
    ai_items = [item for item in items if item.category == "ai" and item.fingerprint not in author_ids]
    finance_items = [item for item in items if item.category == "finance" and item.fingerprint not in author_ids]
    missing_authors = _missing_authors(items, tracked_authors)

    lines = [
        "# 今日 AI 与财经晨报",
        "",
        f"更新时间：{stamp}",
        "",
        "当前默认只保留最近 7 天且能确认发布时间的内容；已接入可选 LLM 两句导语、同题合并和重点作者补查清单。",
        "",
    ]

    next_index = 1
    if author_items:
        section_lines, next_index = _format_grouped_section(CATEGORY_LABELS["authors"], author_items, next_index)
        lines.extend(section_lines)
    if ai_items:
        section_lines, next_index = _format_grouped_section(CATEGORY_LABELS["ai"], ai_items, next_index)
        lines.extend(section_lines)
    if finance_items:
        section_lines, next_index = _format_grouped_section(CATEGORY_LABELS["finance"], finance_items, next_index)
        lines.extend(section_lines)

    if missing_authors:
        lines.extend([
            "## 今日未捕捉到的重点作者",
            "",
            "今天没有在自动抓取里看到这些作者的新内容，你可以按下面的入口手动补查：",
            "",
        ])
        for author in missing_authors:
            homepage = author.homepage_url or "未配置主页"
            hint = author.search_hint or f'{author.name.title()} site:google.com'
            lines.append(f"- {author.name.title()} | 主页：{homepage} | 搜索：`{hint}`")
        lines.append("")

    if not author_items and not ai_items and not finance_items:
        lines.extend(["今天没有筛选出达到阈值、且满足近 7 天条件的内容。", ""])

    return "\n".join(lines).strip() + "\n"


def _append_topic_preview(lines: list[str], items: list[NewsItem], label: str, limit: int) -> None:
    if not items:
        return
    lines.append(f"【{label}】")
    if label == CATEGORY_LABELS["authors"]:
        author_groups: OrderedDict[str, list[NewsItem]] = OrderedDict()
        for item in items:
            subtype = item.author_content_type or "作者专栏"
            author_groups.setdefault(subtype, []).append(item)
        used = 0
        for subtype, subtype_items in author_groups.items():
            if used >= limit:
                break
            lines.append(subtype)
            for item in subtype_items:
                if used >= limit:
                    break
                title = item.translated_title or item.title
                lines.append(title)
                names = "、".join(name.title() for name in item.matched_authors)
                lines.append(f"作者：{names}")
                lines.append(f"导语：{item.translated_summary}")
                lines.append(f"看点：{item.why_it_matters or '值得持续跟踪后续影响。'}")
                if len(item.related_sources) > 1:
                    lines.append(f"同题参考：{'、'.join(item.related_sources)}")
                lines.append(item.link)
                lines.append("")
                used += 1
        return

    grouped = _group_by_topic(items)
    used = 0
    for topic, topic_items in grouped.items():
        if used >= limit:
            break
        lines.append(topic)
        for item in topic_items:
            if used >= limit:
                break
            title = item.translated_title or item.title
            lines.append(title)
            lines.append(f"类型：{item.content_type or '新闻'}")
            lines.append(f"导语：{item.translated_summary}")
            lines.append(f"看点：{item.why_it_matters or '值得持续跟踪后续影响。'}")
            if len(item.related_sources) > 1:
                lines.append(f"同题参考：{'、'.join(item.related_sources)}")
            lines.append(item.link)
            lines.append("")
            used += 1


def format_telegram(items: list[NewsItem], tracked_authors: list[TrackedAuthor]) -> str:
    author_items = [item for item in items if item.matched_authors]
    author_ids = {item.fingerprint for item in author_items}
    ai_items = [item for item in items if item.category == "ai" and item.fingerprint not in author_ids]
    finance_items = [item for item in items if item.category == "finance" and item.fingerprint not in author_ids]
    missing_authors = _missing_authors(items, tracked_authors)

    lines = ["今日 AI 与财经晨报", "仅保留最近 7 天内容", ""]
    _append_topic_preview(lines, author_items, "重点作者追踪", 4)
    _append_topic_preview(lines, ai_items, "AI / 科技", 4)
    _append_topic_preview(lines, finance_items, "财经 / 宏观", 4)

    if missing_authors:
        lines.append("【今日未捕捉到的重点作者】")
        for author in missing_authors[:6]:
            homepage = author.homepage_url or "未配置主页"
            hint = author.search_hint or f'{author.name.title()} site:google.com'
            lines.append(f"- {author.name.title()}")
            lines.append(f"  主页：{homepage}")
            lines.append(f"  搜索：{hint}")

    return "\n".join(lines).strip()
