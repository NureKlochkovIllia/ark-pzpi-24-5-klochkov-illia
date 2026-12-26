"""Перетворення порушень обмежень БД на зрозумілі конфлікти.

Перевірка самою БД, на відміну від попереднього SELECT, не має гонки між запитами.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError

from app.core.errors import ConflictError

CONFLICTS = {
    "uq_users_email": ("email_taken", "Користувач із такою поштою вже є"),
    "uq_rooms_name": ("room_name_taken", "Приміщення з такою назвою вже є"),
    "uq_nodes_serial": ("serial_taken", "Вузол із таким серійним номером вже є"),
    "uq_journal_entries_node_id_kind_started_at": (
        "journal_entry_exists",
        "Такий запис журналу вже є",
    ),
    "fk_measurements_room_id_rooms": (
        "room_has_measurements",
        "Приміщення з вимірюваннями не можна видалити",
    ),
    "fk_nodes_room_id_rooms": ("room_has_nodes", "Спершу перенесіть або видаліть вузли"),
    "fk_journal_entries_room_id_rooms": (
        "room_has_journal",
        "Приміщення із записами журналу не можна видалити",
    ),
    "fk_measurements_node_id_nodes": (
        "node_has_measurements",
        "Вузол із вимірюваннями не видаляють, а деактивують",
    ),
}


@contextmanager
def translate_conflicts() -> Iterator[None]:
    try:
        yield
    except IntegrityError as error:
        # asyncpg зберігає назву порушеного обмеження у вихідному винятку.
        constraint = getattr(error.orig.__cause__, "constraint_name", None)
        if constraint not in CONFLICTS:
            raise
        raise ConflictError(*CONFLICTS[constraint]) from error
