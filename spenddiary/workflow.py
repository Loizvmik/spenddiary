from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from spenddiary.models import TxBatchForStorage, WriteMode


@dataclass
class ProcessResult:
    mode: WriteMode
    pending_id: str | None
    wrote_count: int


def persist_by_mode(
    repo,
    user_id: int,
    mode: WriteMode,
    txs,
    source: str,
    raw_text: str,
    now: datetime,
) -> ProcessResult:
    if mode == WriteMode.autowrite:
        repo.add_transactions(user_id, txs, source, raw_text, now)
        return ProcessResult(mode=mode, pending_id=None, wrote_count=len(txs))

    payload = TxBatchForStorage(txs=txs, source=source, raw_text=raw_text)
    pending_id = repo.add_pending(user_id, payload, now)
    return ProcessResult(mode=mode, pending_id=pending_id, wrote_count=0)

