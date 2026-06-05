from __future__ import annotations
import uuid
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import gspread
from google.oauth2.service_account import Credentials

from spenddiary.models import ParsedTransaction, TxBatchForStorage, UserRecord, WriteMode

SCOPE = ["https://www.googleapis.com/auth/spreadsheets"]


class SheetsRepository:
    def __init__(self, spreadsheet_id: str, service_account_info: dict[str, Any]) -> None:
        creds = Credentials.from_service_account_info(service_account_info, scopes=SCOPE)
        client = gspread.authorize(creds)
        self._sheet = client.open_by_key(spreadsheet_id)
        self.users = self._sheet.worksheet("users")
        self.categories = self._sheet.worksheet("categories")
        self.transactions = self._sheet.worksheet("transactions")
        self.pending = self._sheet.worksheet("pending_transactions")

    @staticmethod
    def bootstrap_headers(repo: "SheetsRepository") -> None:
        repo._ensure_header(repo.users, ["user_id", "username", "write_mode", "created_at", "updated_at"])
        repo._ensure_header(repo.categories, ["user_id", "name", "description", "active"])
        repo._ensure_header(
            repo.transactions,
            ["id", "user_id", "timestamp", "type", "amount", "currency", "category", "description", "source", "raw_text"],
        )
        repo._ensure_header(repo.pending, ["pending_id", "user_id", "payload_json", "created_at", "status"])

    @staticmethod
    def _ensure_header(ws: gspread.Worksheet, header: list[str]) -> None:
        first_row = ws.row_values(1)
        if first_row != header:
            ws.update("A1", [header])

    def upsert_user(self, user_id: int, username: str | None, now: datetime) -> UserRecord:
        values = self.users.get_all_values()
        for i, row in enumerate(values[1:], start=2):
            if row and int(row[0]) == user_id:
                write_mode = row[2] if len(row) >= 3 and row[2] else WriteMode.confirmation.value
                self.users.update(f"B{i}:E{i}", [[username or "", write_mode, row[3], now.isoformat()]])
                return UserRecord(
                    user_id=user_id,
                    username=username,
                    write_mode=WriteMode(write_mode),
                    created_at=datetime.fromisoformat(row[3]),
                    updated_at=now,
                )

        self.users.append_row([str(user_id), username or "", WriteMode.confirmation.value, now.isoformat(), now.isoformat()])
        return UserRecord(
            user_id=user_id,
            username=username,
            write_mode=WriteMode.confirmation,
            created_at=now,
            updated_at=now,
        )

    def get_user_mode(self, user_id: int) -> WriteMode:
        values = self.users.get_all_values()
        for row in values[1:]:
            if row and int(row[0]) == user_id:
                return WriteMode((row[2] or WriteMode.confirmation.value).strip())
        return WriteMode.confirmation

    def set_user_mode(self, user_id: int, mode: WriteMode, now: datetime) -> None:
        values = self.users.get_all_values()
        for i, row in enumerate(values[1:], start=2):
            if row and int(row[0]) == user_id:
                self.users.update(f"C{i}:E{i}", [[mode.value, row[3], now.isoformat()]])
                return
        self.users.append_row([str(user_id), "", mode.value, now.isoformat(), now.isoformat()])

    def get_active_categories(self, user_id: int) -> list[str]:
        result: list[str] = []
        values = self.categories.get_all_values()
        for row in values[1:]:
            if len(row) < 4:
                continue
            if int(row[0]) != user_id:
                continue
            if str(row[3]).strip().lower() in {"1", "true", "yes", "y"}:
                result.append(row[1].strip())
        return result

    def add_pending(self, user_id: int, payload: TxBatchForStorage, now: datetime) -> str:
        pending_id = str(uuid.uuid4())
        self.pending.append_row([pending_id, str(user_id), payload.as_json(), now.isoformat(), "pending"])
        return pending_id

    def get_pending(self, pending_id: str, user_id: int) -> TxBatchForStorage | None:
        values = self.pending.get_all_values()
        for row in values[1:]:
            if len(row) < 5:
                continue
            if row[0] == pending_id and int(row[1]) == user_id and row[4] == "pending":
                return TxBatchForStorage.from_json(row[2])
        return None

    def update_pending_status(self, pending_id: str, user_id: int, status: str) -> None:
        values = self.pending.get_all_values()
        for i, row in enumerate(values[1:], start=2):
            if len(row) < 5:
                continue
            if row[0] == pending_id and int(row[1]) == user_id:
                self.pending.update(f"E{i}", [[status]])
                return

    def add_transactions(self, user_id: int, txs: list[ParsedTransaction], source: str, raw_text: str, now: datetime) -> None:
        rows: list[list[Any]] = []
        for tx in txs:
            tx_id = str(uuid.uuid4())
            tx_dt = tx.date or now
            rows.append(
                [
                    tx_id,
                    str(user_id),
                    tx_dt.isoformat(),
                    tx.type.value,
                    str(Decimal(tx.amount)),
                    tx.currency,
                    tx.category,
                    tx.description,
                    source,
                    raw_text,
                ]
            )
        if rows:
            self.transactions.append_rows(rows)

    def get_category_totals(self, user_id: int, start_date: date | None = None, end_date: date | None = None) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        values = self.transactions.get_all_values()
        for row in values[1:]:
            if len(row) < 7:
                continue
            if int(row[1]) != user_id:
                continue
            try:
                tx_date = datetime.fromisoformat(row[2]).date()
            except Exception:
                continue
            if start_date and tx_date < start_date:
                continue
            if end_date and tx_date > end_date:
                continue
            tx_type = row[3].strip().lower()
            amount_str = row[4].strip()
            category = row[6].strip()
            if not amount_str or not category:
                continue
            try:
                amount = Decimal(amount_str)
            except Exception:
                continue
            if tx_type == "income":
                totals[category] += amount
            else:
                totals[category] -= amount
        return dict(totals)
