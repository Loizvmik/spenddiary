from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from spenddiary.models import ParsedTransaction, WriteMode
from spenddiary.workflow import persist_by_mode
from tests.fake_repository import FakeRepository


def _tx() -> ParsedTransaction:
    return ParsedTransaction(
        type="expense",
        amount=Decimal("250"),
        currency="RUB",
        category="Еда",
        description="Кофе",
    )


def test_autowrite_persists_transactions() -> None:
    repo = FakeRepository()
    now = datetime(2026, 5, 30, 12, 0, 0)
    result = persist_by_mode(repo, 101, WriteMode.autowrite, [_tx()], "text", "купил кофе", now)
    assert result.pending_id is None
    assert result.wrote_count == 1
    assert len(repo.transactions) == 1


def test_confirmation_creates_pending() -> None:
    repo = FakeRepository()
    now = datetime(2026, 5, 30, 12, 0, 0)
    result = persist_by_mode(repo, 101, WriteMode.confirmation, [_tx()], "voice", "купил кофе", now)
    assert result.pending_id is not None
    assert result.wrote_count == 0
    assert len(repo.transactions) == 0
    assert result.pending_id in repo.pending
