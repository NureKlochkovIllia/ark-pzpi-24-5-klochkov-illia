"""HTML of the badges before and after refactoring."""

from enum import Enum
from types import ModuleType

import pytest

STYLE = (
    "display:inline-block;padding:2px 9px;border-radius:999px;"
    "font-size:.78em;font-weight:600;"
)
GREEN = ("#dcfce7", "#166534")
RED = ("#fee2e2", "#991b1b")
YELLOW = ("#fef9c3", "#854d0e")
GREY = ("#f1f5f9", "#64748b")


class Status(Enum):
    PENDING = "pending"
    COMPLETED = "completed"


def html(text: str, colors: tuple[str, str]) -> str:
    background, color = colors
    return f'<span style="{STYLE}background:{background};color:{color}">{text}</span>'


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Status.PENDING, html("pending", YELLOW)),
        (Status.COMPLETED, html("completed", GREEN)),
        ("completed", html("completed", GREEN)),
        ("Completed", html("Completed", GREEN)),
        ("unknown", html("unknown", GREY)),
        (42, html("42", GREY)),
        ('<b>"x"&', html("&lt;b&gt;&quot;x&quot;&amp;", GREY)),
        (None, None),
    ],
)
def test_serialize_enum(badges: ModuleType, value: object, expected: str | None) -> None:
    assert badges.serialize_enum(value) == expected


def test_bool_badge(badges: ModuleType) -> None:
    assert badges.bool_badge(True) == html("Yes", GREEN)
    assert badges.bool_badge(False) == html("No", RED)
    assert badges.bool_badge(True, "Verified", "Stale") == html("Verified", GREEN)
    assert badges.bool_badge(False, "Fresh", "<Stale>") == html("&lt;Stale&gt;", GREY)


@pytest.mark.parametrize(
    ("quantity", "expected"),
    [
        (6, html("6", GREEN)),
        (5, html("5", YELLOW)),
        (1, html("1", YELLOW)),
        (0, html("0", RED)),
        (-3, html("0", RED)),
    ],
)
def test_quantity_badge(badges: ModuleType, quantity: int, expected: str) -> None:
    assert badges.quantity_badge(quantity) == expected
