"""Russian natural-language date resolution for one-day time-off requests.

All relative dates use the same Moscow calendar day as the time-off service.
An omitted year means the closest occurrence today or in the future.  An
explicit year is respected (and the service rejects past dates).  When several
distinct dates are mentioned, do not guess which one should be submitted.
"""

from datetime import date, timedelta
import re

_MONTH_FORMS = {
    1: ("января", "январь", "январе", "янв"),
    2: ("февраля", "февраль", "феврале", "фев"),
    3: ("марта", "март", "марте", "мар"),
    4: ("апреля", "апрель", "апреле", "апр"),
    5: ("мая", "май", "мае"),
    6: ("июня", "июнь", "июне", "июн"),
    7: ("июля", "июль", "июле", "июл"),
    8: ("августа", "август", "августе", "авг"),
    9: ("сентября", "сентябрь", "сентябре", "сен", "сент"),
    10: ("октября", "октябрь", "октябре", "окт"),
    11: ("ноября", "ноябрь", "ноябре", "ноя", "нояб"),
    12: ("декабря", "декабрь", "декабре", "дек"),
}
_MONTH_NUMBERS = {word: number for number, forms in _MONTH_FORMS.items() for word in forms}
_MONTH_PATTERN = "|".join(sorted(map(re.escape, _MONTH_NUMBERS), key=len, reverse=True))

_WEEKDAY_FORMS = {
    0: ("понедельник", "понедельника"),
    1: ("вторник", "вторника"),
    2: ("среда", "среду", "среды"),
    3: ("четверг", "четверга"),
    4: ("пятница", "пятницу", "пятницы"),
    5: ("суббота", "субботу", "субботы"),
    6: ("воскресенье", "воскресенья"),
}
_WEEKDAY_NUMBERS = {word: number for number, forms in _WEEKDAY_FORMS.items() for word in forms}
_WEEKDAY_PATTERN = "|".join(sorted(map(re.escape, _WEEKDAY_NUMBERS), key=len, reverse=True))

_ISO = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_NUMERIC = re.compile(r"(?<![\d.-])(?P<day>\d{1,2})[./](?P<month>\d{1,2})(?:[./](?P<year>\d{4}))?(?!\d)")
_RUSSIAN = re.compile(
    rf"(?<!\d)(?P<day>\d{{1,2}})(?:-(?:го|е|ое))?\s+"
    rf"(?P<month>{_MONTH_PATTERN})\b\.?(?:\s+(?P<year>\d{{4}})(?:\s*(?:года|г\.?))?)?",
)
_WEEKDAY = re.compile(rf"(?<!\w)(?P<weekday>{_WEEKDAY_PATTERN})(?!\w)")
# "10 или 12 февраля" / "с 10 по 12 февраля" are multiple days, never one.
_MULTIPLE_MONTH_DAYS = re.compile(
    rf"\b\d{{1,2}}(?:-го)?\s*(?:и|или|,|[-–]|по)\s*"
    rf"\d{{1,2}}(?:-го)?\s+(?:{_MONTH_PATTERN})\b"
)
_RELATIVE = re.compile(r"(?<!\w)(?:сегодня|завтра|послезавтра)(?!\w)")
_IN_DAYS = re.compile(r"\bчерез\s+(\d{1,3})\s+(?:день|дня|дней|сутки|суток)\b")
_IN_WEEK = re.compile(r"\bчерез\s+неделю\b")
_NEXT = re.compile(r"\bследующ(?:ий|ую|ее|ей|его)\b")


def _day_month(day_number: int, month: int, year: int | None, today: date) -> date | None:
    if year is not None:
        try:
            return date(year, month, day_number)
        except ValueError:
            return None

    # Year is omitted: next valid occurrence. In particular, Feb 29 rolls to
    # the next leap year rather than producing a fabricated February date.
    for candidate_year in range(today.year, min(today.year + 9, 10000)):
        try:
            candidate = date(candidate_year, month, day_number)
        except ValueError:
            continue
        if candidate >= today:
            return candidate
    return None


def resolve_date_phrase(value: str, *, today: date) -> date | None:
    """Resolve one unambiguous date in a Russian phrase; never infer from no date.

    Examples: 'в пятницу', '10 февраля', '10.02', 'послезавтра', '2027-02-10'.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.casefold().replace("ё", "е")
    if _MULTIPLE_MONTH_DAYS.search(text):
        return None
    candidates: list[date] = []
    spans: list[tuple[int, int]] = []
    bad_date = False

    def add(match: re.Match, day: date | None) -> None:
        nonlocal bad_date
        spans.append(match.span())
        if day is None:
            bad_date = True
        else:
            candidates.append(day)

    def overlaps(match: re.Match) -> bool:
        return any(match.start() < end and match.end() > start for start, end in spans)

    for match in _ISO.finditer(text):
        try:
            day = date.fromisoformat(match.group())
        except ValueError:
            day = None
        add(match, day)

    for match in _NUMERIC.finditer(text):
        if not overlaps(match):
            day_number, month_number = int(match['day']), int(match['month'])
            year = int(match['year']) if match['year'] else None
            add(match, _day_month(day_number, month_number, year, today))

    for match in _RUSSIAN.finditer(text):
        if not overlaps(match):
            year = int(match['year']) if match['year'] else None
            add(match, _day_month(int(match['day']), _MONTH_NUMBERS[match['month']], year, today))

    for match in _IN_DAYS.finditer(text):
        if not overlaps(match):
            add(match, today + timedelta(days=int(match.group(1))))
    for match in _IN_WEEK.finditer(text):
        if not overlaps(match):
            add(match, today + timedelta(days=7))
    for match in _RELATIVE.finditer(text):
        if not overlaps(match):
            add(match, today + timedelta(days={"сегодня": 0, "завтра": 1, "послезавтра": 2}[match.group()]))

    for match in _WEEKDAY.finditer(text):
        if overlaps(match):
            continue
        weekday = _WEEKDAY_NUMBERS[match['weekday']]
        # "следующую пятницу" means the Friday in the following calendar
        # week. With no modifier ("в пятницу"), choose the nearest one.
        prefix = text[max(0, match.start() - 35):match.start()]
        if _NEXT.search(prefix) and not re.search(r"[.!?;]", prefix):
            next_monday = today + timedelta(days=7 - today.weekday())
            day = next_monday + timedelta(days=weekday)
        else:
            day = today + timedelta(days=(weekday - today.weekday()) % 7)
        add(match, day)

    if bad_date or not candidates or len(set(candidates)) != 1:
        return None
    return candidates[0]
