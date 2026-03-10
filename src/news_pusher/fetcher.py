from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from .config import Source
from .models import NewsItem


USER_AGENT = "news-pusher/0.1 (+https://local.project)"


class AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        attr_map = dict(attrs)
        href = (attr_map.get("href") or "").strip()
        if href:
            self._href = href
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or self._href is None:
            return
        text = unescape(" ".join(self._buffer))
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            self.links.append((self._href, text))
        self._href = None
        self._buffer = []


def _strip_html(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return unescape(cleaned).strip()


def _parse_pub_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _fetch_bytes(url: str, timeout: int) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def _fetch_feed(source: Source, timeout: int) -> list[NewsItem]:
    payload = _fetch_bytes(source.url, timeout)
    root = ET.fromstring(payload)
    items: list[NewsItem] = []

    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        summary = _strip_html(node.findtext("description") or "")
        published = _parse_pub_date(node.findtext("pubDate"))
        if not title or not link:
            continue
        items.append(
            NewsItem(
                title=title,
                link=link,
                summary=summary,
                source_name=source.name,
                category=source.category,
                published_at=published,
            )
        )

    for entry in root.findall("{http://www.w3.org/2005/Atom}entry"):
        title = (entry.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
        summary = _strip_html(entry.findtext("{http://www.w3.org/2005/Atom}summary") or "")
        updated = _parse_pub_date(entry.findtext("{http://www.w3.org/2005/Atom}updated"))
        link = ""
        for link_node in entry.findall("{http://www.w3.org/2005/Atom}link"):
            href = link_node.attrib.get("href", "").strip()
            rel = link_node.attrib.get("rel", "alternate")
            if href and rel == "alternate":
                link = href
                break
        if not title or not link:
            continue
        items.append(
            NewsItem(
                title=title,
                link=link,
                summary=summary,
                source_name=source.name,
                category=source.category,
                published_at=updated,
            )
        )

    return items


def _fetch_html_listing(source: Source, timeout: int) -> list[NewsItem]:
    payload = _fetch_bytes(source.url, timeout)
    html = payload.decode("utf-8", errors="ignore")
    parser = AnchorParser()
    parser.feed(html)

    parsed_base = urlparse(source.url)
    domain = parsed_base.netloc
    include_patterns = source.include_patterns or []
    blocked_titles = {"subscribe", "sign in", "log in", "newsletter", "home", "latest"}

    items: list[NewsItem] = []
    seen_links: set[str] = set()
    for href, text in parser.links:
        link = urljoin(source.url, href)
        parsed = urlparse(link)
        normalized_text = text.strip()
        lower_text = normalized_text.lower()
        if parsed.netloc and domain not in parsed.netloc:
            continue
        if not normalized_text or len(normalized_text) < 25:
            continue
        if lower_text in blocked_titles:
            continue
        if include_patterns and not any(pattern in parsed.path.lower() for pattern in include_patterns):
            continue
        if link in seen_links:
            continue
        seen_links.add(link)
        items.append(
            NewsItem(
                title=normalized_text,
                link=link,
                summary="",
                source_name=source.name,
                category=source.category,
                published_at=None,
            )
        )
        if len(items) >= 20:
            break
    return items


def fetch_source(source: Source, timeout: int = 20) -> list[NewsItem]:
    if source.mode == "html":
        return _fetch_html_listing(source, timeout)
    return _fetch_feed(source, timeout)
