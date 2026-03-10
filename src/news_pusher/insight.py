from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from .models import NewsItem


PODCAST_HINTS = [
    "podcast",
    "hard fork",
    "latent space",
    "dwarkesh",
    "all-in",
    "no priors",
    "gradient dissent",
    "lex fridman",
]

AUTHOR_DEFAULTS = {
    "zanny beddoes": "她通常会把宏观、政策与全球秩序放在一起观察，适合拿来判断中长期趋势。",
    "martin wolf": "他的价值通常不在快讯本身，而在于帮你理解全球宏观框架和政策含义。",
    "gillian tett": "她擅长把金融市场、制度变化和隐藏风险串起来，常能补上新闻没有写出的结构层。",
    "rana foroohar": "她常从资本、产业政策和地缘经济切入，适合用来把事件放回长期趋势里看。",
    "kara swisher": "她更擅长捕捉科技行业权力结构和关键人物博弈，常能提供新闻之外的行业语境。",
    "ben thompson": "他的强项是把产品、商业模式和竞争格局讲清楚，适合理解一家公司真正的战略变化。",
    "casey newton": "他长期跟踪平台、内容分发和 AI 产品化，适合观察技术如何真正影响用户与舆论。",
    "brad stone": "他常提供科技公司与创始人层面的细节，价值在于帮助你补齐产业内部视角。",
    "john lanchester": "他的文章通常不是单点信息，而是帮助你建立更完整的经济和社会叙事背景。",
    "jill lepore": "她会提供更强的历史纵深，适合拿来判断一个技术或社会议题的长期意义。",
}

TOPIC_LABELS = [
    ("openai", "OpenAI 与模型竞争格局"),
    ("anthropic", "Anthropic 与 Claude 路线"),
    ("claude", "Claude 产品与模型能力"),
    ("deepmind", "DeepMind 与 Google AI 战略"),
    ("gemini", "Gemini 产品与模型路线"),
    ("nvidia", "英伟达与算力供给"),
    ("chip", "芯片与算力供需"),
    ("semiconductor", "半导体产业链"),
    ("agent", "AI Agent 落地"),
    ("inference", "推理成本与部署效率"),
    ("data center", "数据中心与基础设施"),
    ("robot", "机器人与具身智能"),
    ("earnings", "财报与经营表现"),
    ("fed", "美联储政策路径"),
    ("federal reserve", "美联储政策路径"),
    ("inflation", "通胀变化"),
    ("rate", "利率预期"),
    ("treasury", "美债与资金价格"),
    ("tariff", "关税与贸易政策"),
    ("china", "中国政策与产业变化"),
    ("bitcoin", "加密资产与风险偏好"),
]


def _first_sentence(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return ""
    parts = re.split(r"(?<=[。！？.!?])\s+", clean)
    return parts[0][:120].strip()


def _extract_topic(text: str) -> str:
    lower = text.lower()
    for keyword, label in TOPIC_LABELS:
        if keyword in lower:
            return label
    return ""


def _looks_like_podcast(item: NewsItem) -> bool:
    source_text = f"{item.source_name} {item.title}".lower()
    return any(hint in source_text for hint in PODCAST_HINTS)


def _extract_guest(title: str) -> str:
    clean = re.sub(r"^#?\d+\s*[:\-–]?\s*", "", title).strip()
    match = re.match(r"([^:|\-–]{2,80})\s*[:\-–]\s*(.+)", clean)
    if match:
        candidate = match.group(1).strip()
        if 1 <= len(candidate.split()) <= 6:
            return candidate
    with_match = re.search(r"\bwith\s+([A-Z][A-Za-z.'\-]+(?:\s+[A-Z][A-Za-z.'\-]+){0,4})", title)
    if with_match:
        return with_match.group(1).strip()
    return ""


def _build_podcast_note(item: NewsItem) -> str:
    guest = _extract_guest(item.title)
    topic = _extract_topic(f"{item.title} {item.summary}")
    first_sentence = _first_sentence(item.translated_summary or item.summary)

    if guest and topic:
        return f"这期内容采访了 {guest}，重点聊的是{topic}；价值不只在信息量，更在于能听到一线参与者怎么判断这件事。"
    if guest and first_sentence:
        return f"这期内容采访了 {guest}，核心围绕“{first_sentence}”展开，适合快速抓住当事人的观察和判断。"
    if topic:
        return f"这期节目把重点放在{topic}，通常比新闻快讯更适合理解分歧点、背景和未来可能的演变。"
    if first_sentence:
        return f"这期内容的重点是“{first_sentence}”，更适合作为理解这个议题的一手讨论材料。"
    return "这期节目更像一场深度对谈，价值在于它通常会补上新闻标题之外的背景、判断框架和分歧。"


def _build_author_note(item: NewsItem) -> str:
    author_names = [name.lower() for name in item.matched_authors]
    display = "、".join(name.title() for name in item.matched_authors)
    topic = _extract_topic(f"{item.title} {item.summary}")
    first_sentence = _first_sentence(item.translated_summary or item.summary)

    for author in author_names:
        if author in AUTHOR_DEFAULTS and topic:
            return f"这篇来自 {display} 的持续跟踪，重点讨论{topic}；{AUTHOR_DEFAULTS[author]}"
        if author in AUTHOR_DEFAULTS and first_sentence:
            return f"这篇来自 {display}，核心在讲“{first_sentence}”；{AUTHOR_DEFAULTS[author]}"
        if author in AUTHOR_DEFAULTS:
            return f"这篇来自 {display}；{AUTHOR_DEFAULTS[author]}"

    if topic:
        return f"这篇文章的价值不只在信息本身，更在于它围绕{topic}给出了一个可持续跟踪的观察角度。"
    return f"这篇文章来自你设定的重点作者 {display}，更适合用来建立长期判断，而不是只看单条快讯。"


def _build_news_note(item: NewsItem) -> str:
    text = f"{item.title} {item.summary} {item.source_name}"
    topic = _extract_topic(text)
    first_sentence = _first_sentence(item.translated_summary or item.summary)

    if topic and first_sentence:
        return f"这条消息真正值得看的点在于{topic}。摘要里提到“{first_sentence}”，说明它不只是表态，更可能影响后续产业或市场预期。"
    if topic:
        return f"这条消息真正值得看的点在于{topic}，后续值得继续跟踪它对行业节奏、政策预期或资产价格的影响。"
    if first_sentence:
        return f"这条消息的核心信息是“{first_sentence}”，适合用来快速判断这件事接下来会不会继续发酵。"

    if item.published_at:
        age = datetime.now(timezone.utc) - item.published_at
        if age <= timedelta(hours=12):
            return "这是一条刚发布不久的消息，价值在于时效性强，适合继续盯后续反应和二次传播。"

    if item.category == "ai":
        return "这条内容处在 AI 与科技产业链上，值得关注它究竟带来的是短期噪音，还是新的产品和产业信号。"
    return "这条内容与宏观或金融市场相关，值得继续观察它会不会改变市场对政策和资产价格的预期。"


def build_why_it_matters(item: NewsItem) -> str:
    if _looks_like_podcast(item):
        return _build_podcast_note(item)
    if item.matched_authors:
        return _build_author_note(item)
    return _build_news_note(item)
