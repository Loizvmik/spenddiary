from __future__ import annotations

from datetime import date, datetime


def parse_date_input(raw: str) -> date:
    value = raw.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError("Используйте формат дат YYYY-MM-DD или DD.MM.YYYY")


def parse_period_input(raw: str) -> tuple[date, date]:
    cleaned = raw.replace("—", "-").replace("–", "-").replace(" по ", " ").replace(" to ", " ")
    parts = [part for part in cleaned.split() if part]
    if len(parts) != 2:
        raise ValueError("Укажите период так: 2026-05-01 2026-05-31")
    start_date = parse_date_input(parts[0])
    end_date = parse_date_input(parts[1])
    if end_date < start_date:
        raise ValueError("Конечная дата не может быть раньше начальной")
    return start_date, end_date
