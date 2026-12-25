"""Behaviour of the working-hours module before and after refactoring."""

from datetime import datetime
from itertools import product
from types import ModuleType
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

import after.working_hours as new
import before.working_hours as old

KYIV = ZoneInfo("Europe/Kyiv")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

SHIFT = {"open": "08:00", "close": "22:00"}
SHORT = {"open": "09:00", "close": "18:00"}
NIGHT = {"open": "22:00", "close": "06:00"}
EVENING = {"open": "10:00", "close": "24:00"}
FULL = {"open": "00:00", "close": "24:00"}

OPEN_ERROR = "Value error, Invalid open time '{}', expected HH:MM (00:00–23:59)"
CLOSE_ERROR = "Value error, Invalid close time '{}', expected HH:MM (00:00–23:59) or 24:00"


def at(day: int, hour: int, minute: int = 0) -> datetime:
    """Kyiv time in the week of 21.12.2026, where day 1 is Monday."""
    return datetime(2026, 12, 20 + day, hour, minute, tzinfo=KYIV)


# --- validation ------------------------------------------------------------

@pytest.mark.parametrize("value", ["00:00", "08:30", "19:59", "23:59"])
def test_valid_time_is_kept(working_hours: ModuleType, value: str) -> None:
    hours = working_hours.DayHours(open=value, close=value)
    assert (hours.open, hours.close) == (value, value)


def test_close_accepts_24_00(working_hours: ModuleType) -> None:
    assert working_hours.DayHours(open="08:00", close="24:00").close == "24:00"


@pytest.mark.parametrize(
    ("field", "value", "template"),
    [
        *(("open", v, OPEN_ERROR) for v in ("24:00", "8:00", "12:60", "25:00", "", "abc")),
        *(("close", v, CLOSE_ERROR) for v in ("24:01", "8:00", "12:60", "25:00", "", "abc")),
    ],
)
def test_invalid_time_message(
    working_hours: ModuleType, field: str, value: str, template: str
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        working_hours.DayHours(**{**SHIFT, field: value})
    (error,) = exc_info.value.errors()
    assert error["loc"] == (field,)
    assert error["msg"] == template.format(value)


# --- is_always_open --------------------------------------------------------

@pytest.mark.parametrize(
    ("week", "expected"),
    [
        (dict.fromkeys(DAYS, FULL), True),
        ({}, False),
        ({**dict.fromkeys(DAYS, FULL), "wed": None}, False),
        ({**dict.fromkeys(DAYS, FULL), "sun": EVENING}, False),
        ({**dict.fromkeys(DAYS, FULL), "mon": {"open": "00:00", "close": "23:59"}}, False),
    ],
)
def test_is_always_open(working_hours: ModuleType, week: dict, expected: bool) -> None:
    assert working_hours.WorkingHours(**week).is_always_open() is expected


# --- format_human ----------------------------------------------------------

@pytest.mark.parametrize(
    ("week", "expected"),
    [
        (dict.fromkeys(DAYS, FULL), "Цілодобово 24/7"),
        ({}, "Пн–Нд вих."),
        (dict.fromkeys(DAYS, SHIFT), "Пн–Нд 08:00–22:00"),
        (
            {**dict.fromkeys(DAYS[:5], SHIFT), "sat": SHORT},
            "Пн–Пт 08:00–22:00; Сб 09:00–18:00; Нд вих.",
        ),
        (
            {"tue": SHIFT, "wed": SHIFT, "fri": SHIFT},
            "Пн вих.; Вт–Ср 08:00–22:00; Чт вих.; Пт 08:00–22:00; Сб–Нд вих.",
        ),
        ({"fri": NIGHT, "sat": NIGHT}, "Пн–Чт вих.; Пт–Сб 22:00–06:00; Нд вих."),
        (
            {**dict.fromkeys(DAYS, SHIFT), "sun": {"open": "08:00", "close": "21:00"}},
            "Пн–Сб 08:00–22:00; Нд 08:00–21:00",
        ),
    ],
)
def test_format_human(working_hours: ModuleType, week: dict, expected: str) -> None:
    assert working_hours.WorkingHours(**week).format_human() == expected


# --- compute_is_open_now ---------------------------------------------------

@pytest.mark.parametrize(
    ("week", "now", "expected"),
    [
        pytest.param({"mon": SHIFT}, at(1, 12), True, id="inside the shift"),
        pytest.param({"mon": SHIFT}, at(1, 7, 59), False, id="before opening"),
        pytest.param({"mon": SHIFT}, at(1, 8), True, id="at opening"),
        pytest.param({"mon": SHIFT}, at(1, 21, 59), True, id="last minute"),
        pytest.param({"mon": SHIFT}, at(1, 22), False, id="at closing"),
        pytest.param({"mon": SHIFT}, at(2, 12), False, id="closed day"),
        pytest.param({"mon": NIGHT}, at(1, 21, 59), False, id="before the night shift"),
        pytest.param({"mon": NIGHT}, at(1, 23), True, id="night shift today"),
        pytest.param({"mon": NIGHT}, at(2, 5, 59), True, id="night shift from yesterday"),
        pytest.param({"mon": NIGHT}, at(2, 6), False, id="night shift is over"),
        pytest.param({"sun": NIGHT}, at(1, 3), True, id="night shift from Sunday to Monday"),
        pytest.param({"mon": NIGHT, "tue": SHIFT}, at(2, 7), False, id="between shifts"),
        pytest.param({"mon": EVENING}, at(1, 23, 59), True, id="24:00, last minute"),
        pytest.param({"mon": EVENING}, at(1, 9, 59), False, id="24:00, before opening"),
        pytest.param({"mon": EVENING}, at(2, 0), False, id="24:00, next day"),
        # Known defect of the original code: the shift starts on Monday evening,
        # yet Monday 03:00 is reported as open. Refactoring must not change it.
        pytest.param({"mon": NIGHT}, at(1, 3), True, id="early hours of the first day"),
    ],
)
def test_is_open_now(
    working_hours: ModuleType, week: dict, now: datetime, expected: bool
) -> None:
    schedule = working_hours.WorkingHours(**week)
    assert working_hours.compute_is_open_now(schedule, now) is expected
    assert working_hours.compute_is_open_now(week, now) is expected


def test_is_open_now_without_schedule(working_hours: ModuleType) -> None:
    assert working_hours.compute_is_open_now(None, at(1, 12)) is None


def test_is_open_now_with_invalid_dict(working_hours: ModuleType) -> None:
    invalid = {"mon": {"open": "24:00", "close": "25:00"}}
    assert working_hours.compute_is_open_now(invalid, at(1, 12)) is None


@pytest.mark.parametrize(("hour", "expected"), [(7, False), (8, True), (22, False)])
def test_naive_time_is_kyiv_time(
    working_hours: ModuleType, hour: int, expected: bool
) -> None:
    now = datetime(2026, 12, 21, hour)
    assert working_hours.compute_is_open_now({"mon": SHIFT}, now) is expected


@pytest.mark.parametrize(("day", "expected"), [(FULL, True), (None, False)])
def test_default_time(
    working_hours: ModuleType, day: dict | None, expected: bool
) -> None:
    assert working_hours.compute_is_open_now(dict.fromkeys(DAYS, day)) is expected


# --- storage format --------------------------------------------------------

def test_closed_day_stays_null_in_json(working_hours: ModuleType) -> None:
    schedule = working_hours.WorkingHours(mon=SHIFT, tue=None)
    schedule.format_human()
    data = {**dict.fromkeys(DAYS), "mon": SHIFT}
    assert schedule.tue is None
    assert schedule.model_dump() == data
    assert schedule.model_dump_json() == (
        '{"mon":{"open":"08:00","close":"22:00"},"tue":null,"wed":null,'
        '"thu":null,"fri":null,"sat":null,"sun":null}'
    )
    restored = working_hours.WorkingHours.model_validate_json(schedule.model_dump_json())
    assert restored == schedule


def test_json_schema_is_the_same() -> None:
    assert new.WorkingHours.model_json_schema() == old.WorkingHours.model_json_schema()


# --- parse_legacy_string ---------------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("24/7", dict.fromkeys(DAYS, FULL)),
        ("Mon-Sun 08:00-22:00", dict.fromkeys(DAYS, SHIFT)),
        (
            "Mon-Fri: 8:00-22:00; Sat 09:00-18:00",
            {**dict.fromkeys(DAYS[:5], SHIFT), "sat": SHORT, "sun": None},
        ),
        ("Сб–Пн 09:00–18:00", {**dict.fromkeys(DAYS), "sat": SHORT, "sun": SHORT, "mon": SHORT}),
        ("", None),
        ("   ", None),
        ("щодня", None),
        ("Mon 25:00-26:00", None),
    ],
)
def test_parse_legacy_string(
    working_hours: ModuleType, text: str, expected: dict | None
) -> None:
    assert working_hours.parse_legacy_string(text) == expected


# --- direct comparison of the two versions ---------------------------------

def test_versions_agree_for_every_minute() -> None:
    same_time = {"open": "09:00", "close": "09:00"}
    midnight = {"open": "10:00", "close": "00:00"}
    kinds = (None, SHIFT, SHORT, NIGHT, EVENING, FULL, same_time, midnight)
    for yesterday, today in product(kinds, repeat=2):
        week = {"mon": yesterday, "tue": today}
        old_week, new_week = old.WorkingHours(**week), new.WorkingHours(**week)
        for minute in range(24 * 60):
            now = at(2, *divmod(minute, 60))
            assert new.compute_is_open_now(new_week, now) is old.compute_is_open_now(
                old_week, now
            ), (week, now)


def test_versions_format_every_week_equally() -> None:
    for days in product((None, SHIFT, NIGHT, FULL), repeat=7):
        week = dict(zip(DAYS, days))
        old_week, new_week = old.WorkingHours(**week), new.WorkingHours(**week)
        assert new_week.format_human() == old_week.format_human()
        assert new_week.is_always_open() is old_week.is_always_open()
