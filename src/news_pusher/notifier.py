from __future__ import annotations

import json
from urllib.request import Request, urlopen


def send_telegram(bot_token: str, chat_id: str, text: str, timeout: int = 20) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    request = Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        response.read()
