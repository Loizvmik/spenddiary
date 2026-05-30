from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest

from spenddiary.models import ParsedTransaction
from spenddiary.service import render_transactions_for_user, validate_transactions


def test_validate_transactions_sets_date_if_missing() -> None:
    now = datetime(2026, 5, 30, 10, 0, 0)
    tx = ParsedTransaction(
        type="expense",
        amount=Decimal("250"),
        currency="RUB",
        category="Еда",
        description="Кофе",
        date=None,
    )
    validated = validate_transactions([tx], ["Еда"], now)
    assert validated[0].date == now


def test_validate_transactions_rejects_unknown_category() -> None:
    now = datetime(2026, 5, 30, 10, 0, 0)
    tx = ParsedTransaction(
        type="expense",
        amount=Decimal("250"),
        currency="RUB",
        category="Транспорт",
        description="Такси",
    )
    with pytest.raises(ValueError, match="Unknown category"):
        validate_transactions([tx], ["Еда"], now)


def test_render_multi_transactions_message() -> None:
    txs = [
        ParsedTransaction(
            type="expense",
            amount=Decimal("250"),
            currency="RUB",
            category="Еда",
            description="Кофе",
        ),
        ParsedTransaction(
            type="income",
            amount=Decimal("10000"),
            currency="RUB",
            category="Зарплата",
            description="Перевод",
        ),
    ]
    text = render_transactions_for_user(txs)
    assert "1. expense" in text
    assert "2. income" in text

