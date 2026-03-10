from __future__ import annotations

import json
from urllib.parse import quote
from urllib.request import Request, urlopen


USER_AGENT = "news-pusher/0.1 (+https://local.project)"


def translate_to_zh(text: str, timeout: int = 20) -> str:
    clean = (text or "").strip()
    if not clean:
        return clean

    query = quote(clean[:1200])
    url = (
        "https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl=auto&tl=zh-CN&dt=t&q={query}"
    )
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        payload = response.read().decode("utf-8")

    data = json.loads(payload)
    segments = data[0] if data and data[0] else []
    return "".join(segment[0] for segment in segments if segment and segment[0]).strip()
