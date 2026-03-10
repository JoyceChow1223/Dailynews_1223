from __future__ import annotations

from .models import NewsItem


TOPIC_RULES: list[tuple[tuple[str, ...], str]] = [
    (("anthropic", "claude", "deepmind", "gemini", "openai", "chatgpt", "gpt", "meta", "microsoft", "google", "amazon"), "大公司"),
    (("nvidia", "chip", "gpu", "semiconductor", "data center", "inference", "cloud", "compute"), "基础设施"),
    (("robot", "robotics", "humanoid", "boston dynamics", "physical intelligence", "pi ", "figure", "embodied"), "具身智能"),
    (("earnings", "stocks", "market", "revenue", "profit", "guidance"), "市场与财报"),
    (("fed", "federal reserve", "rate", "inflation", "treasury", "bond", "yield", "tariff", "trade", "china", "geopolit", "sanction"), "贸易与地缘政治"),
]

PODCAST_HINTS = (
    "podcast",
    "hard fork",
    "latent space",
    "dwarkesh",
    "all-in",
    "no priors",
    "gradient dissent",
    "lex fridman",
    "episode",
)

INTERVIEW_HINTS = (
    "interview",
    "conversation",
    "q&a",
    "qa",
    "talks with",
    "with ",
)

COLUMN_HINTS = (
    "opinion",
    "column",
    "essay",
    "analysis",
    "commentary",
    "stratechery",
    "platformer",
    "new yorker",
    "the atlantic",
)


def classify_topic(item: NewsItem) -> str:
    text = f"{item.title} {item.summary} {item.source_name}".lower()
    for keywords, label in TOPIC_RULES:
        if any(keyword in text for keyword in keywords):
            return label
    return "其他"


def detect_content_type(item: NewsItem) -> str:
    text = f"{item.title} {item.source_name} {item.link}".lower()
    if any(hint in text for hint in PODCAST_HINTS):
        return "播客"
    if item.matched_authors or any(hint in text for hint in COLUMN_HINTS):
        return "专栏"
    return "新闻"


def detect_author_content_type(item: NewsItem) -> str | None:
    if not item.matched_authors:
        return None
    text = f"{item.title} {item.summary} {item.source_name} {item.link}".lower()
    if any(hint in text for hint in PODCAST_HINTS):
        return "作者播客"
    if any(hint in text for hint in INTERVIEW_HINTS):
        return "作者访谈"
    return "作者专栏"
