"""Checklist due dates measured from assignment in Moscow time."""
from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

COMPANY_TIMEZONE = ZoneInfo("Europe/Moscow")


def calculate_deadline(assigned_at: datetime, value: int, unit: str) -> date:
    if value <= 0:
        raise ValueError("Duration must be positive")
    # Срок заканчивается в конце полученной даты по времени компании
    start = assigned_at.astimezone(COMPANY_TIMEZONE).date()
    if unit == "day":
        return start + timedelta(days=value)
    if unit == "week":
        return start + timedelta(weeks=value)
    if unit == "month":
        # Календарный месяц: 31 января + месяц = последний день февраля
        months = start.year * 12 + start.month - 1 + value
        year, month_index = divmod(months, 12)
        month = month_index + 1
        return date(year, month, min(start.day, monthrange(year, month)[1]))
    raise ValueError("Unsupported duration unit")
