from __future__ import annotations

from datetime import datetime

from spenddiary.models import ParsedTransaction, TxBatchForStorage, WriteMode


class FakeRepository:
    def __init__(self) -> None:
        self.modes: dict[int, WriteMode] = {}
        self.categories: dict[int, list[str]] = {}
        self.pending: dict[str, tuple[int, TxBatchForStorage, str]] = {}
        self.transactions: list[tuple[int, list[ParsedTransaction], str, str, datetime]] = []
        self._next = 1

    def get_user_mode(self, user_id: int) -> WriteMode:
        return self.modes.get(user_id, WriteMode.confirmation)

    def set_user_mode(self, user_id: int, mode: WriteMode, now: datetime) -> None:
        _ = now
        self.modes[user_id] = mode

    def get_active_categories(self, user_id: int) -> list[str]:
        return self.categories.get(user_id, [])

    def add_pending(self, user_id: int, payload: TxBatchForStorage, now: datetime) -> str:
        _ = now
        pid = f"p-{self._next}"
        self._next += 1
        self.pending[pid] = (user_id, payload, "pending")
        return pid

    def get_pending(self, pending_id: str, user_id: int) -> TxBatchForStorage | None:
        data = self.pending.get(pending_id)
        if data is None:
            return None
        if data[0] != user_id or data[2] != "pending":
            return None
        return data[1]

    def update_pending_status(self, pending_id: str, user_id: int, status: str) -> None:
        data = self.pending.get(pending_id)
        if data and data[0] == user_id:
            self.pending[pending_id] = (data[0], data[1], status)

    def add_transactions(self, user_id: int, txs: list[ParsedTransaction], source: str, raw_text: str, now: datetime) -> None:
        self.transactions.append((user_id, txs, source, raw_text, now))

