"""Add elevator, event, and work order business entities.

Revision ID: 0003_business_entities
Revises: 0002_video_checksum
Create Date: 2026-12-21
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_business_entities"
down_revision: Union[str, Sequence[str], None] = "0002_video_checksum"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "elevator",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("elevator_code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("building_name", sa.String(length=100), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_elevator_elevator_code",
        "elevator",
        ["elevator_code"],
        unique=True,
    )
    op.create_index("ix_elevator_status", "elevator", ["status"])
    op.create_index(
        "ix_elevator_building_name",
        "elevator",
        ["building_name"],
    )

    op.add_column(
        "device",
        sa.Column("elevator_id", sa.BigInteger(), nullable=True),
    )
    op.create_index("ix_device_elevator_id", "device", ["elevator_id"])
    op.create_foreign_key(
        "fk_device_elevator_id_elevator",
        "device",
        "elevator",
        ["elevator_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_table(
        "detection_event",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("event_key", sa.String(length=150), nullable=False),
        sa.Column("track_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "event_type",
            sa.String(length=50),
            server_default=sa.text("'enter_elevator'"),
            nullable=False,
        ),
        sa.Column("class_name", sa.String(length=50), nullable=False),
        sa.Column(
            "confidence",
            sa.Numeric(precision=5, scale=4),
            nullable=False,
        ),
        sa.Column("bbox", sa.JSON(), nullable=True),
        sa.Column(
            "direction",
            sa.String(length=20),
            server_default=sa.text("'unknown'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("first_frame_index", sa.Integer(), nullable=False),
        sa.Column("confirmed_frame_index", sa.Integer(), nullable=True),
        sa.Column("closed_frame_index", sa.Integer(), nullable=True),
        sa.Column(
            "first_video_time_ms",
            sa.Numeric(precision=14, scale=3),
            nullable=False,
        ),
        sa.Column(
            "confirmed_video_time_ms",
            sa.Numeric(precision=14, scale=3),
            nullable=True,
        ),
        sa.Column(
            "closed_video_time_ms",
            sa.Numeric(precision=14, scale=3),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["video_source.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["detection_task.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_detection_event_event_key",
        "detection_event",
        ["event_key"],
        unique=True,
    )
    op.create_index(
        "ix_detection_event_task_id",
        "detection_event",
        ["task_id"],
    )
    op.create_index(
        "ix_detection_event_source_id",
        "detection_event",
        ["source_id"],
    )
    op.create_index(
        "ix_detection_event_status",
        "detection_event",
        ["status"],
    )
    op.create_index(
        "ix_detection_event_first_time",
        "detection_event",
        ["first_video_time_ms"],
    )
    op.create_index(
        "ix_detection_event_task_track",
        "detection_event",
        ["task_id", "track_id"],
    )

    op.add_column(
        "alarm_record",
        sa.Column("event_id", sa.BigInteger(), nullable=True),
    )
    op.create_index(
        "ix_alarm_record_event_id",
        "alarm_record",
        ["event_id"],
        unique=True,
    )
    op.create_foreign_key(
        "fk_alarm_record_event_id_detection_event",
        "alarm_record",
        "detection_event",
        ["event_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.create_table(
        "work_order",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("work_order_no", sa.String(length=50), nullable=False),
        sa.Column("alarm_id", sa.BigInteger(), nullable=True),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "priority",
            sa.String(length=20),
            server_default=sa.text("'normal'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("assigned_user_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("due_time", sa.DateTime(), nullable=True),
        sa.Column("completed_time", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["alarm_id"],
            ["alarm_record.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assigned_user_id"],
            ["sys_user.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["sys_user.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_work_order_work_order_no",
        "work_order",
        ["work_order_no"],
        unique=True,
    )
    op.create_index("ix_work_order_alarm_id", "work_order", ["alarm_id"])
    op.create_index("ix_work_order_status", "work_order", ["status"])
    op.create_index("ix_work_order_priority", "work_order", ["priority"])
    op.create_index(
        "ix_work_order_assigned_user_id",
        "work_order",
        ["assigned_user_id"],
    )
    op.create_index(
        "ix_work_order_created_at",
        "work_order",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_work_order_created_at", table_name="work_order")
    op.drop_index(
        "ix_work_order_assigned_user_id",
        table_name="work_order",
    )
    op.drop_index("ix_work_order_priority", table_name="work_order")
    op.drop_index("ix_work_order_status", table_name="work_order")
    op.drop_index("ix_work_order_alarm_id", table_name="work_order")
    op.drop_index("ix_work_order_work_order_no", table_name="work_order")
    op.drop_table("work_order")

    op.drop_constraint(
        "fk_alarm_record_event_id_detection_event",
        "alarm_record",
        type_="foreignkey",
    )
    op.drop_index("ix_alarm_record_event_id", table_name="alarm_record")
    op.drop_column("alarm_record", "event_id")

    op.drop_index(
        "ix_detection_event_task_track",
        table_name="detection_event",
    )
    op.drop_index(
        "ix_detection_event_first_time",
        table_name="detection_event",
    )
    op.drop_index(
        "ix_detection_event_status",
        table_name="detection_event",
    )
    op.drop_index(
        "ix_detection_event_source_id",
        table_name="detection_event",
    )
    op.drop_index(
        "ix_detection_event_task_id",
        table_name="detection_event",
    )
    op.drop_index(
        "ix_detection_event_event_key",
        table_name="detection_event",
    )
    op.drop_table("detection_event")

    op.drop_constraint(
        "fk_device_elevator_id_elevator",
        "device",
        type_="foreignkey",
    )
    op.drop_index("ix_device_elevator_id", table_name="device")
    op.drop_column("device", "elevator_id")

    op.drop_index("ix_elevator_building_name", table_name="elevator")
    op.drop_index("ix_elevator_status", table_name="elevator")
    op.drop_index("ix_elevator_elevator_code", table_name="elevator")
    op.drop_table("elevator")
