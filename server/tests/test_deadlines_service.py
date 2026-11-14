import pytest
from datetime import datetime, date, timezone, timedelta

from src.services.deadlines import calculate_deadline


def test_calculate_deadline_days():
    assigned_at = datetime(
        2026, 1, 10, 12, 0, tzinfo=timezone.utc
    )

    result = calculate_deadline(assigned_at, 5, "day")

    assert result == date(2026, 1, 15)


def test_calculate_deadline_weeks():
    assigned_at = datetime(
        2026, 1, 10, 12, 0, tzinfo=timezone.utc
    )

    result = calculate_deadline(assigned_at, 2, "week")

    assert result == date(2026, 1, 24)


def test_calculate_deadline_months():
    assigned_at = datetime(
        2026, 1, 15, 12, 0, tzinfo=timezone.utc
    )

    result = calculate_deadline(assigned_at, 2, "month")

    assert result == date(2026, 3, 15)


def test_month_end_is_handled_correctly():
    assigned_at = datetime(
        2026, 1, 31, 12, 0, tzinfo=timezone.utc
    )

    result = calculate_deadline(assigned_at, 1, "month")

    assert result == date(2026, 2, 28)


def test_leap_year_is_handled_correctly():
    assigned_at = datetime(
        2024, 1, 31, 12, 0, tzinfo=timezone.utc
    )

    result = calculate_deadline(assigned_at, 1, "month")

    assert result == date(2024, 2, 29)


def test_timezone_is_converted_to_moscow():
    assigned_at = datetime(
        2026, 1, 10, 22, 0, tzinfo=timezone.utc
    )

    result = calculate_deadline(assigned_at, 1, "day")

    assert result == date(2026, 1, 12)


@pytest.mark.parametrize("value", [0, -1, -10])
def test_non_positive_duration_raises_error(value):
    assigned_at = datetime(
        2026, 1, 10, 12, 0, tzinfo=timezone.utc
    )

    with pytest.raises(ValueError, match="Duration must be positive"):
        calculate_deadline(assigned_at, value, "day")


def test_unsupported_duration_unit_raises_error():
    assigned_at = datetime(
        2026, 1, 10, 12, 0, tzinfo=timezone.utc
    )

    with pytest.raises(ValueError, match="Unsupported duration unit"):
        calculate_deadline(assigned_at, 1, "year")