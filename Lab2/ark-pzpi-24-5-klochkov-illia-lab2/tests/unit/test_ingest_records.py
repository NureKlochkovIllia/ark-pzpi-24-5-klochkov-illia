from datetime import UTC, datetime, timedelta

import pytest

from app.models import MetricCode, Role
from app.services.ingest_records import RecordRejectedError, parse_record

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
AT = "2026-12-23T11:59:30Z"


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ({"at": AT, "co2": 1}, "unknown_unit"),
        ({"co2_ppm": 800}, "missing_time"),
        ({"at": None, "co2_ppm": 800}, "missing_time"),
        ({"at": "2026-12-23T12:05:01Z", "co2_ppm": 800}, "time_in_future"),
        ({"at": AT}, "no_values"),
        ({"at": AT, "co2_ppm": None}, "no_values"),
        ({"at": AT, "co2_ppm": "800"}, "invalid_value"),
        ({"at": AT, "co2_ppm": True}, "invalid_value"),
        ({"at": AT, "co2_ppm": float("nan")}, "invalid_value"),
        ({"at": AT, "co2_ppm": float("inf")}, "invalid_value"),
        ({"at": AT, "co2_ppm": 10**400}, "invalid_value"),
        ({"at": AT, "temp_c": 20, "temp_f": 68}, "invalid_value"),
        ({"at": "2026-12-23T11:59:30", "co2_ppm": 800}, "invalid_value"),
        ({"at": 1766490000, "co2_ppm": 800}, "invalid_value"),
        ({"at": "0001-01-01T00:00:00+05:00", "co2_ppm": 800}, "invalid_value"),
        ("not a record", "invalid_value"),
    ],
)
def test_broken_record_is_rejected(raw, reason):
    with pytest.raises(RecordRejectedError) as error:
        parse_record(raw, NOW)
    assert error.value.reason == reason


def test_null_channel_is_skipped():
    parsed = parse_record({"at": AT, "co2_ppm": 800, "humidity": None}, NOW)
    assert parsed.values == {MetricCode.CO2: 800}


def test_fahrenheit_is_converted():
    parsed = parse_record({"at": AT, "temp_f": 212}, NOW)
    assert parsed.values == {MetricCode.TEMPERATURE: 100}


def test_small_clock_skew_is_accepted():
    at = (NOW + timedelta(minutes=5)).isoformat()
    assert parse_record({"at": at, "co2_ppm": 800}, NOW).measured_at == NOW + timedelta(minutes=5)


@pytest.mark.parametrize(
    ("role", "other", "expected"),
    [
        (Role.ADMIN, Role.OPERATOR, True),
        (Role.OPERATOR, Role.VIEWER, True),
        (Role.VIEWER, Role.OPERATOR, False),
        (Role.OPERATOR, Role.ADMIN, False),
    ],
)
def test_role_hierarchy(role, other, expected):
    assert role.includes(other) is expected
