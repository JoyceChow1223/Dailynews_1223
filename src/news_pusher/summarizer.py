from __future__ import annotations

import json
from urllib.request import Request, urlopen


API_URL = "https://api.openai.com/v1/responses"


def generate_brief(api_key: str, model: str, title: str, summary: str, source_name: str, timeout: int = 30) -> dict[str, str]:
    prompt = (
        "请把下面的内容整理成两句中文导语。"
        "第一句只讲发生了什么，第二句只讲为什么值得看。"
        "不要使用项目符号，不要重复标题，不要超过80个中文字符每句。"
        "输出严格 JSON，字段是 summary_zh 和 angle_zh。\n\n"
        f"来源: {source_name}\n"
        f"标题: {title}\n"
        f"摘要: {summary or '无摘要'}"
    )
    payload = json.dumps(
        {
            "model": model,
            "input": prompt,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "brief",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "summary_zh": {"type": "string"},
                            "angle_zh": {"type": "string"}
                        },
                        "required": ["summary_zh", "angle_zh"],
                        "additionalProperties": False
                    }
                }
            }
        }
    ).encode("utf-8")
    request = Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        raw = json.loads(response.read().decode("utf-8"))

    output_text = raw.get("output_text", "").strip()
    if output_text:
        return json.loads(output_text)

    for item in raw.get("output", []):
        for content in item.get("content", []):
            text = content.get("text")
            if text:
                return json.loads(text)

    raise ValueError("No structured output returned from OpenAI response.")
