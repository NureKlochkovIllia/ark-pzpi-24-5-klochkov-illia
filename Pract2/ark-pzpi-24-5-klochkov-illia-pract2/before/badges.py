"""Badge helpers of the Pharmix admin panel (excerpt from _widgets.py)."""

from html import escape
from typing import Any

# ──────────────────────────────────────────────
# Low-level badge HTML helpers
# ──────────────────────────────────────────────

_BADGE_STYLE = (
    "display:inline-block;padding:2px 9px;border-radius:999px;"
    "font-size:.78em;font-weight:600;"
)

_PALETTES: dict[str, tuple[str, str]] = {
    "pending":   ("#fef9c3", "#854d0e"),
    "paid":      ("#dbeafe", "#1d4ed8"),
    "ready":     ("#cffafe", "#0e7490"),
    "completed": ("#dcfce7", "#166534"),
    "collected": ("#dcfce7", "#166534"),
    "booked":    ("#e0e7ff", "#4338ca"),
    "cancelled": ("#f1f5f9", "#64748b"),
    "online":      ("#dbeafe", "#1d4ed8"),
    "in_pharmacy": ("#e0e7ff", "#4338ca"),
    "admin":     ("#fee2e2", "#991b1b"),
    "moderator": ("#fef9c3", "#854d0e"),
    "manager":   ("#dbeafe", "#1d4ed8"),
    "user":      ("#f1f5f9", "#64748b"),
    "tablet":    ("#f0fdf4", "#15803d"),
    "capsule":   ("#fdf4ff", "#7e22ce"),
    "syrup":     ("#fff7ed", "#c2410c"),
    "ointment":  ("#fefce8", "#a16207"),
    "injection": ("#fff1f2", "#be123c"),
    "drops":     ("#f0f9ff", "#0369a1"),
    "spray":     ("#f0fdfa", "#0f766e"),
    "powder":    ("#fafaf9", "#44403c"),
    "other":     ("#f8fafc", "#475569"),
    # bool-like labels
    "verified":  ("#dcfce7", "#166534"),
    "fresh":     ("#dcfce7", "#166534"),
    "stale":     ("#fee2e2", "#991b1b"),
    "active":    ("#dcfce7", "#166534"),
    "disabled":  ("#fee2e2", "#991b1b"),
    "approved":  ("#dcfce7", "#166534"),
    "rx":        ("#fdf4ff", "#7e22ce"),
    "otc":       ("#f0fdf4", "#15803d"),
    "yes":       ("#dcfce7", "#166534"),
    "no":        ("#fee2e2", "#991b1b"),
}


def _badge(text: str) -> str:
    bg, color = _PALETTES.get(text.lower(), ("#f1f5f9", "#64748b"))
    return (
        f'<span style="{_BADGE_STYLE}background:{bg};color:{color}">'
        f"{escape(text)}</span>"
    )


def _badge_custom(text: str, bg: str, color: str) -> str:
    return (
        f'<span style="{_BADGE_STYLE}background:{bg};color:{color}">'
        f"{escape(text)}</span>"
    )


def status_badge(value: str) -> str:
    return _badge(value)


def bool_badge(value: bool, true_label: str = "Yes", false_label: str = "No") -> str:
    return _badge(true_label if value else false_label)


def quantity_badge(qty: int) -> str:
    if qty > 5:
        return _badge_custom(str(qty), "#dcfce7", "#166534")
    if qty > 0:
        return _badge_custom(str(qty), "#fef9c3", "#854d0e")
    return _badge_custom("0", "#fee2e2", "#991b1b")


# ──────────────────────────────────────────────
# Caller
# ──────────────────────────────────────────────

def serialize_enum(value: Any) -> str | None:
    """List/detail branch of EnumBadgeField.serialize_value without starlette-admin."""
    if value is None:
        return None
    raw = value.value if hasattr(value, "value") else str(value)
    return status_badge(raw)
