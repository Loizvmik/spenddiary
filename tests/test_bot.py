from datetime import date

import pytest

from spenddiary.date_filters import parse_period_input


def test_parse_period_input_iso() -> None:
    start_date, end_date = parse_period_input("2026-05-01 2026-05-31")
    assert start_date == date(2026, 5, 1)
    assert end_date == date(2026, 5, 31)


def test_parse_period_input_ru_format() -> None:
    start_date, end_date = parse_period_input("01.05.2026 31.05.2026")
    assert start_date == date(2026, 5, 1)
    assert end_date == date(2026, 5, 31)


def test_parse_period_input_rejects_invalid_order() -> None:
    with pytest.raises(ValueError):
        parse_period_input("2026-05-31 2026-05-01")
