from __future__ import annotations

from decimal import Decimal

import pytest

from spenddiary.models import LLMTransactionsResponse, ParsedTransaction, TxType


def test_llm_response_from_array() -> None:
    payload = [
        {
            "type": "expense",
            "amount": 250,
            "currency": "rub",
            "category": "Еда",
            "description": "кофе",
        }
    ]
    parsed = LLMTransactionsResponse.from_any(payload)
    assert len(parsed.transactions) == 1
    assert parsed.transactions[0].type == TxType.expense
    assert parsed.transactions[0].currency == "RUB"


def test_llm_response_from_object() -> None:
    payload = {
        "transactions": [
            {
                "type": "income",
                "amount": "1000",
                "currency": "RUB",
                "category": "Зарплата",
                "description": "аванс",
            }
        ]
    }
    parsed = LLMTransactionsResponse.from_any(payload)
    assert len(parsed.transactions) == 1
    assert parsed.transactions[0].amount == Decimal("1000")


def test_amount_must_be_positive() -> None:
    with pytest.raises(ValueError):
        ParsedTransaction(
            type="expense",
            amount=0,
            currency="RUB",
            category="Еда",
            description="кофе",
        )


def test_llm_response_from_single_transaction_object() -> None:
    payload = {
        "type": "expense",
        "amount": 350,
        "currency": "rub",
        "category": "Еда",
        "description": "обед",
    }
    parsed = LLMTransactionsResponse.from_any(payload)
    assert len(parsed.transactions) == 1
    assert parsed.transactions[0].currency == "RUB"


def test_llm_response_from_items_wrapper() -> None:
    payload = {
        "items": [
            {
                "type": "income",
                "amount": 5000,
                "currency": "RUB",
                "category": "Зарплата",
                "description": "премия",
            }
        ]
    }
    parsed = LLMTransactionsResponse.from_any(payload)
    assert len(parsed.transactions) == 1
