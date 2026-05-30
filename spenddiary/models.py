from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class WriteMode(str, Enum):
    confirmation = "confirmation"
    autowrite = "autowrite"


class TxType(str, Enum):
    expense = "expense"
    income = "income"


class UserRecord(BaseModel):
    user_id: int
    username: str | None = None
    write_mode: WriteMode = WriteMode.confirmation
    created_at: datetime
    updated_at: datetime


class CategoryRecord(BaseModel):
    user_id: int
    name: str
    description: str = ""
    active: bool = True


class ParsedTransaction(BaseModel):
    type: TxType
    amount: Decimal
    currency: str = "RUB"
    category: str
    description: str
    date: datetime | None = None

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("amount must be > 0")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper() if value else "RUB"

    @field_validator("category", "description")
    @classmethod
    def non_empty_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be empty")
        return value


class PendingBatch(BaseModel):
    pending_id: str
    user_id: int
    payload_json: str
    created_at: datetime
    status: str = "pending"


class TxBatchForStorage(BaseModel):
    txs: list[ParsedTransaction]
    source: str
    raw_text: str

    def as_json(self) -> str:
        return self.model_dump_json()

    @classmethod
    def from_json(cls, payload: str) -> "TxBatchForStorage":
        return cls.model_validate_json(payload)


class LLMTransactionsResponse(BaseModel):
    transactions: list[ParsedTransaction] = Field(default_factory=list)

    @classmethod
    def from_any(cls, payload: Any) -> "LLMTransactionsResponse":
        if isinstance(payload, list):
            return cls(transactions=[ParsedTransaction.model_validate(item) for item in payload])
        if isinstance(payload, dict):
            # Common wrappers returned by different LLM prompts.
            for key in ("transactions", "items", "data", "result"):
                value = payload.get(key)
                if isinstance(value, list):
                    return cls(transactions=[ParsedTransaction.model_validate(item) for item in value])
            # Sometimes model returns one transaction object directly.
            if {"type", "amount", "category", "description"}.issubset(payload.keys()):
                return cls(transactions=[ParsedTransaction.model_validate(payload)])
        raise ValueError("LLM response has unsupported shape")
