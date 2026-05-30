from __future__ import annotations

from datetime import datetime

from spenddiary.models import ParsedTransaction


def validate_transactions(
    transactions: list[ParsedTransaction],
    active_categories: list[str],
    now: datetime,
) -> list[ParsedTransaction]:
    category_set = {c.strip() for c in active_categories}
    validated: list[ParsedTransaction] = []
    for tx in transactions:
        if tx.amount <= 0:
            raise ValueError("Invalid amount: must be > 0")
        if tx.category not in category_set:
            raise ValueError(f"Unknown category: {tx.category}")
        if tx.date is None:
            tx.date = now
        validated.append(tx)
    return validated


def render_transactions_for_user(transactions: list[ParsedTransaction]) -> str:
    lines = []
    for idx, tx in enumerate(transactions, start=1):
        lines.append(
            f"{idx}. {tx.type.value} | {tx.amount} {tx.currency} | {tx.category} | {tx.description} | {tx.date.isoformat() if tx.date else '-'}"
        )
    return "\n".join(lines)

