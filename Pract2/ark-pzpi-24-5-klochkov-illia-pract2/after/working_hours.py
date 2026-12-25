"""
Structured working-hours schema for pharmacies.

Storage: JSONB column with 7 weekday keys (mon … sun).
Each day is either null (closed) or {"open": "HH:MM", "close": "HH:MM"}.
"24/7" is represented as all days {"open": "00:00", "close": "24:00"}.

Overnight shifts (close <= open) are supported: e.g. {"open": "22:00", "close": "06:00"}
means the pharmacy closes at 06:00 the next morning.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, field_validator, model_validator


# ---------------------------------------------------------------------------
# Time-string validator helpers
# ---------------------------------------------------------------------------

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_TIME_OR_24_RE = re.compile(r"^(([01]\d|2[0-3]):[0-5]\d|24:00)$")


def _valid_time(v: str, name: str, pattern: re.Pattern[str], expected: str) -> str:
    if not pattern.match(v):
        raise ValueError(f"Invalid {name} time '{v}', expected {expected}")
    return v


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class DayHours(BaseModel):
    """Open/close hours for a single day.

    close may equal open or be "earlier" to represent overnight shifts.
    close="24:00" means end of calendar day (same as "00:00" next day).
    """

    open: str
    close: str

    @field_validator("open")
    @classmethod
    def validate_open(cls, v: str) -> str:
        return _valid_time(v, "open", _TIME_RE, "HH:MM (00:00–23:59)")

    @field_validator("close")
    @classmethod
    def validate_close(cls, v: str) -> str:
        return _valid_time(v, "close", _TIME_OR_24_RE, "HH:MM (00:00–23:59) or 24:00")

    def is_full_day(self) -> bool:
        return self.open == "00:00" and self.close == "24:00"

    def describe(self) -> str:
        return f"{self.open}–{self.close}"

    def covers(self, minute: int) -> bool:
        """Whether the shift of this day includes the given minute of the same day."""
        o = _to_minutes(self.open)
        c = _to_minutes(self.close)

        if c == 24 * 60:  # "24:00" — open until end of day
            return minute >= o
        if c > o:  # normal day shift
            return o <= minute < c
        # Overnight shift starting today (close wraps to tomorrow)
        return minute >= o or minute < c

    def covers_next_day(self, minute: int) -> bool:
        """Whether the overnight shift of this day includes a minute of the next day."""
        o = _to_minutes(self.open)
        c = _to_minutes(self.close)
        # Overnight: close < open (close wraps to next day)
        return c <= o and minute < c


class ClosedDay:
    """Null Object for a closed day: answers the same questions as DayHours."""

    def is_full_day(self) -> bool:
        return False

    def describe(self) -> str:
        return "вих."

    def covers(self, minute: int) -> bool:
        return False

    def covers_next_day(self, minute: int) -> bool:
        return False


CLOSED_DAY = ClosedDay()


_DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class WorkingHours(BaseModel):
    """Weekly schedule — each weekday is either null (closed) or a DayHours."""

    mon: DayHours | None = None
    tue: DayHours | None = None
    wed: DayHours | None = None
    thu: DayHours | None = None
    fri: DayHours | None = None
    sat: DayHours | None = None
    sun: DayHours | None = None

    @model_validator(mode="before")
    @classmethod
    def _accept_dict(cls, values: Any) -> Any:
        """Pass through dicts (from JSONB) unchanged; everything else too."""
        return values

    def hours_for(self, day: str) -> DayHours | ClosedDay:
        """Hours of the given weekday; a null day becomes CLOSED_DAY."""
        hours = getattr(self, day)
        return CLOSED_DAY if hours is None else hours

    def is_always_open(self) -> bool:
        """Returns True when every day is 00:00–24:00."""
        return all(self.hours_for(d).is_full_day() for d in _DAYS)

    def format_human(self) -> str:
        """Short human-readable representation, e.g. 'Пн–Пт 08:00–22:00; Сб 09:00–18:00; Нд вих.'"""
        if self.is_always_open():
            return "Цілодобово 24/7"

        _UA = {"mon": "Пн", "tue": "Вт", "wed": "Ср", "thu": "Чт",
               "fri": "Пт", "sat": "Сб", "sun": "Нд"}

        # group consecutive days with same hours
        parts: list[str] = []
        group_start: str | None = None
        group_prev: str | None = None
        group_hours: DayHours | ClosedDay = CLOSED_DAY

        def _flush(start: str, end: str, hours: DayHours | ClosedDay) -> str:
            label = _UA[start] if start == end else f"{_UA[start]}–{_UA[end]}"
            return f"{label} {hours.describe()}"

        days = list(_DAYS)
        for i, day in enumerate(days):
            dh = self.hours_for(day)
            same = dh == group_hours
            if group_start is None:
                group_start = day
                group_prev = day
                group_hours = dh
            elif same:
                group_prev = day
            else:
                parts.append(_flush(group_start, group_prev, group_hours))
                group_start = day
                group_prev = day
                group_hours = dh
        if group_start is not None:
            parts.append(_flush(group_start, group_prev, group_hours))

        return "; ".join(parts)


# ---------------------------------------------------------------------------
# is_open_now
# ---------------------------------------------------------------------------

_KYIV = ZoneInfo("Europe/Kyiv")
_DAY_IDX = {d: i for i, d in enumerate(_DAYS)}


def _to_minutes(hhmm: str) -> int:
    """Convert "HH:MM" or "24:00" to minutes-since-midnight."""
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def compute_is_open_now(
    wh: WorkingHours | dict | None,
    now: datetime | None = None,
) -> bool | None:
    """Return True/False if wh is set, None if schedule is absent.

    Handles overnight shifts (close <= open, e.g. 22:00–06:00).
    `now` is for testing; defaults to the current Kyiv wall-clock time.
    """
    if wh is None:
        return None

    # Accept raw dict (from JSONB) as well as a parsed WorkingHours
    if isinstance(wh, dict):
        try:
            wh = WorkingHours.model_validate(wh)
        except Exception:
            return None

    if now is None:
        now = datetime.now(_KYIV)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=_KYIV)

    # isoweekday(): 1=Mon … 7=Sun
    day_key = _DAYS[now.isoweekday() - 1]
    current_min = now.hour * 60 + now.minute

    today = wh.hours_for(day_key)

    # Overnight from the *previous* day (e.g. prev closes at 06:00 today)
    prev_day_key = _DAYS[(now.isoweekday() - 2) % 7]
    yesterday = wh.hours_for(prev_day_key)
    # If we are currently before close_prev, we are in yesterday's overnight window
    if yesterday.covers_next_day(current_min):
        return True

    return today.covers(current_min)


# ---------------------------------------------------------------------------
# Legacy-string parser (for migration + fallback)
# ---------------------------------------------------------------------------

# Day-name → weekday key
_DAY_MAP: dict[str, str] = {
    "mon": "mon", "monday": "mon", "пн": "mon",
    "tue": "tue", "tuesday": "tue", "вт": "tue",
    "wed": "wed", "wednesday": "wed", "ср": "wed",
    "thu": "thu", "thursday": "thu", "чт": "thu",
    "fri": "fri", "friday": "fri", "пт": "fri",
    "sat": "sat", "saturday": "sat", "сб": "sat",
    "sun": "sun", "sunday": "sun", "нд": "sun",
}

_ALL_DAYS = list(_DAYS)

_RANGE_DAY_RE = re.compile(
    r"([a-zа-яіїє]+)[\-–]([a-zа-яіїє]+)\s*:?\s*(\d{1,2}:\d{2})\s*[\-–]\s*(\d{1,2}:\d{2})",
    re.IGNORECASE,
)
_SINGLE_DAY_RE = re.compile(
    r"([a-zа-яіїє]+)\s*:?\s*(\d{1,2}:\d{2})\s*[\-–]\s*(\d{1,2}:\d{2})",
    re.IGNORECASE,
)


def _normalize_time(t: str) -> str:
    """'9:00' → '09:00', '24:00' stays as is."""
    h, m = t.split(":")
    return f"{int(h):02d}:{m}"


def _expand_range(start: str, end: str) -> list[str]:
    """Expand a day range like 'mon'→'fri' to ['mon','tue','wed','thu','fri']."""
    s = _DAY_MAP.get(start.lower())
    e = _DAY_MAP.get(end.lower())
    if s is None or e is None:
        return []
    si, ei = _ALL_DAYS.index(s), _ALL_DAYS.index(e)
    if si <= ei:
        return _ALL_DAYS[si : ei + 1]
    # Wrapping range (e.g. Fri–Mon)
    return _ALL_DAYS[si:] + _ALL_DAYS[: ei + 1]


def parse_legacy_string(s: str) -> dict | None:
    """Best-effort conversion of old free-text working_hours to structured dict.

    Returns a dict compatible with WorkingHours, or None on failure.

    Supported patterns:
      "24/7"
      "Mon-Sun 08:00-22:00"
      "Mon-Fri: 09:00-21:00"
      "Mon-Fri 09:00-21:00; Sat 10:00-18:00"
    """
    if not s or not s.strip():
        return None

    s = s.strip()

    # 24/7
    if re.fullmatch(r"24\s*/\s*7", s, re.IGNORECASE):
        return {d: {"open": "00:00", "close": "24:00"} for d in _DAYS}

    result: dict[str, dict | None] = {d: None for d in _DAYS}
    matched_any = False

    # Split on semicolons or commas for multiple segments
    segments = re.split(r"[;,]", s)
    for seg in segments:
        seg = seg.strip()
        if not seg:
            continue

        # Try range pattern first: "Mon-Fri 08:00-22:00"
        m = _RANGE_DAY_RE.search(seg)
        if m:
            days = _expand_range(m.group(1), m.group(2))
            try:
                open_t = _normalize_time(m.group(3))
                close_t = _normalize_time(m.group(4))
            except ValueError:
                continue
            for d in days:
                result[d] = {"open": open_t, "close": close_t}
            matched_any = True
            continue

        # Single day: "Sat 10:00-18:00"
        m = _SINGLE_DAY_RE.search(seg)
        if m:
            day = _DAY_MAP.get(m.group(1).lower())
            if day is None:
                continue
            try:
                open_t = _normalize_time(m.group(2))
                close_t = _normalize_time(m.group(3))
            except ValueError:
                continue
            result[day] = {"open": open_t, "close": close_t}
            matched_any = True

    if not matched_any:
        return None

    # Validate via the model before returning
    try:
        WorkingHours.model_validate(result)
    except Exception:
        return None

    return result
