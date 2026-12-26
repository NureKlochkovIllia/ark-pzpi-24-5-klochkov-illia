"""Початкова схема та довідник показників."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Діапазони вимірювання датчиків; значення поза ними вважаються збоєм.
METRICS = [
    {"code": "co2", "unit": "ppm", "min_value": 300, "max_value": 10000},
    {"code": "pm25", "unit": "µg/m³", "min_value": 0, "max_value": 1000},
    {"code": "temperature", "unit": "°C", "min_value": -40, "max_value": 85},
    {"code": "humidity", "unit": "%", "min_value": 0, "max_value": 100},
]

# Порядок створення враховує зовнішні ключі.
TABLES = ["metrics", "rooms", "users", "nodes", "thresholds", "journal_entries", "measurements"]


def create_metrics() -> None:
    metrics = op.create_table(
        "metrics",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("unit", sa.String(length=16), nullable=False),
        sa.Column("min_value", sa.Double(), nullable=False),
        sa.Column("max_value", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_metrics")),
    )
    op.bulk_insert(metrics, METRICS)


def create_rooms() -> None:
    op.create_table(
        "rooms",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("floor", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("plan_x", sa.Double(), nullable=True),
        sa.Column("plan_y", sa.Double(), nullable=True),
        sa.Column("outdoor_co2_ppm", sa.Integer(), server_default=sa.text("420"), nullable=False),
        sa.Column("qr_token", sa.Uuid(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("plan_x BETWEEN 0 AND 1", name=op.f("ck_rooms_plan_x_fraction")),
        sa.CheckConstraint("plan_y BETWEEN 0 AND 1", name=op.f("ck_rooms_plan_y_fraction")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rooms")),
        sa.UniqueConstraint("name", name=op.f("uq_rooms_name")),
        sa.UniqueConstraint("qr_token", name=op.f("uq_rooms_qr_token")),
    )


def create_users() -> None:
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=60), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "admin",
                "operator",
                "viewer",
                name="role",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column(
            "locale",
            sa.Enum(
                "uk", "en", name="locale", native_enum=False, create_constraint=True, length=16
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )


def create_nodes() -> None:
    op.create_table(
        "nodes",
        sa.Column("room_id", sa.BigInteger(), nullable=False),
        sa.Column("serial", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("api_key_hash", sa.String(length=64), nullable=False),
        sa.Column("firmware_version", sa.String(length=32), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"], name=op.f("fk_nodes_room_id_rooms"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_nodes")),
        sa.UniqueConstraint("api_key_hash", name=op.f("uq_nodes_api_key_hash")),
        sa.UniqueConstraint("serial", name=op.f("uq_nodes_serial")),
    )
    op.create_index(op.f("ix_nodes_room_id"), "nodes", ["room_id"], unique=False)


def create_thresholds() -> None:
    op.create_table(
        "thresholds",
        sa.Column("room_id", sa.BigInteger(), nullable=False),
        sa.Column("metric_code", sa.String(length=16), nullable=False),
        sa.Column(
            "direction",
            sa.Enum(
                "above",
                "below",
                name="direction",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column("limit_value", sa.Double(), nullable=False),
        sa.Column("hysteresis", sa.Double(), nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.CheckConstraint("hysteresis > 0", name=op.f("ck_thresholds_positive_hysteresis")),
        sa.ForeignKeyConstraint(
            ["metric_code"], ["metrics.code"], name=op.f("fk_thresholds_metric_code_metrics")
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"], name=op.f("fk_thresholds_room_id_rooms"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_thresholds")),
        sa.UniqueConstraint(
            "room_id",
            "metric_code",
            "direction",
            name=op.f("uq_thresholds_room_id_metric_code_direction"),
        ),
    )


def create_journal_entries() -> None:
    op.create_table(
        "journal_entries",
        sa.Column("room_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "ventilation",
                "cleaning",
                name="journalkind",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("node_id", sa.BigInteger(), nullable=True),
        sa.Column("people_present", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("note", sa.String(length=500), server_default="", nullable=False),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.CheckConstraint(
            "ended_at >= started_at", name=op.f("ck_journal_entries_ends_after_start")
        ),
        sa.ForeignKeyConstraint(
            ["node_id"],
            ["nodes.id"],
            name=op.f("fk_journal_entries_node_id_nodes"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_journal_entries_room_id_rooms"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_journal_entries_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_journal_entries")),
        sa.UniqueConstraint(
            "node_id", "kind", "started_at", name=op.f("uq_journal_entries_node_id_kind_started_at")
        ),
    )
    op.create_index(
        op.f("ix_journal_entries_room_id_started_at"),
        "journal_entries",
        ["room_id", "started_at"],
        unique=False,
    )


def create_measurements() -> None:
    op.create_table(
        "measurements",
        sa.Column("node_id", sa.BigInteger(), nullable=False),
        sa.Column("room_id", sa.BigInteger(), nullable=False),
        sa.Column("metric_code", sa.String(length=16), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("value", sa.Double(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "valid",
                "suspect",
                "faulty",
                name="measurementstatus",
                native_enum=False,
                create_constraint=True,
                length=16,
            ),
            nullable=False,
        ),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.ForeignKeyConstraint(
            ["metric_code"], ["metrics.code"], name=op.f("fk_measurements_metric_code_metrics")
        ),
        sa.ForeignKeyConstraint(
            ["node_id"],
            ["nodes.id"],
            name=op.f("fk_measurements_node_id_nodes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["rooms.id"],
            name=op.f("fk_measurements_room_id_rooms"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_measurements")),
        sa.UniqueConstraint(
            "node_id",
            "metric_code",
            "measured_at",
            name=op.f("uq_measurements_node_id_metric_code_measured_at"),
        ),
    )
    op.create_index(
        op.f("ix_measurements_room_id_metric_code_measured_at"),
        "measurements",
        ["room_id", "metric_code", "measured_at"],
        unique=False,
    )


def upgrade() -> None:
    create_metrics()
    create_rooms()
    create_users()
    create_nodes()
    create_thresholds()
    create_journal_entries()
    create_measurements()


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
