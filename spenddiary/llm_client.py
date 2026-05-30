from __future__ import annotations

import json

from openai import OpenAI

from spenddiary.models import LLMTransactionsResponse


class OpenRouterClient:
    def __init__(self, api_key: str, model: str) -> None:
        self.model = model
        self.client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    def parse_transactions(self, text: str, categories: list[str]) -> list:
        prompt = (
            "You are a finance extraction assistant. "
            "Extract one or more transactions from Russian text. "
            "Return valid JSON only. "
            "Preferred shape: {\"transactions\": [...]} and no markdown/code fences. "
            "Each item must include: type(expense|income), amount(number), currency, category, description, optional date(ISO-8601). "
            f"Allowed categories: {', '.join(categories)}. "
            "Use only allowed category values exactly. "
            "If no valid transaction exists, return []"
        )
        completion = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text},
            ],
        )
        content = completion.choices[0].message.content or '{"transactions":[]}'
        content = content.strip()
        if content.startswith("```"):
            parts = content.split("```")
            content = parts[1] if len(parts) > 1 else content
            content = content.replace("json", "", 1).strip()
        data = json.loads(content)
        parsed = LLMTransactionsResponse.from_any(data)
        return parsed.transactions
