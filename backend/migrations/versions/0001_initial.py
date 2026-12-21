"""Initial project schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sys_user",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "role",
            sa.String(length=20),
            server_default=sa.text("'operator'"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "token_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column("last_login_time", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_sys_user_username",
        "sys_user",
        ["username"],
        unique=True,
    )

    op.create_table(
        "device",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("device_type", sa.String(length=30), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'offline'"),
            nullable=False,
        ),
        sa.Column("last_seen_time", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_device_status", "device", ["status"])
    op.create_index("ix_device_type", "device", ["device_type"])

    op.create_table(
        "video_source",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.BigInteger(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=True),
        sa.Column("source_uri", sa.String(length=500), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("mime_type", sa.String(length=100), nullable=True),
        sa.Column("file_size", sa.BigInteger(), nullable=True),
        sa.Column(
            "duration_seconds",
            sa.Numeric(precision=12, scale=3),
            nullable=True,
        ),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("fps", sa.Numeric(precision=8, scale=3), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column("roi_config", sa.JSON(), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["sys_user.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["device_id"],
            ["device.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_video_source_type",
        "video_source",
        ["source_type"],
    )
    op.create_index(
        "ix_video_source_status",
        "video_source",
        ["status"],
    )
    op.create_index(
        "ix_video_source_device_id",
        "video_source",
        ["device_id"],
    )

    op.create_table(
        "detection_task",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("task_name", sa.String(length=100), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column("config_snapshot", sa.JSON(), nullable=True),
        sa.Column(
            "progress",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "processed_frames",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("total_frames", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("start_time", sa.DateTime(), nullable=True),
        sa.Column("end_time", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["sys_user.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["video_source.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_detection_task_source_id",
        "detection_task",
        ["source_id"],
    )
    op.create_index(
        "ix_detection_task_status",
        "detection_task",
        ["status"],
    )
    op.create_index(
        "ix_detection_task_created_at",
        "detection_task",
        ["created_at"],
    )

    op.create_table(
        "detection_record",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("frame_index", sa.Integer(), nullable=False),
        sa.Column(
            "video_time_ms",
            sa.Numeric(precision=14, scale=3),
            nullable=False,
        ),
        sa.Column("track_id", sa.BigInteger(), nullable=True),
        sa.Column("class_name", sa.String(length=50), nullable=False),
        sa.Column(
            "confidence",
            sa.Numeric(precision=5, scale=4),
            nullable=False,
        ),
        sa.Column("bbox", sa.JSON(), nullable=False),
        sa.Column("in_roi", sa.Boolean(), nullable=False),
        sa.Column("violation_state", sa.String(length=20), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["detection_task.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_detection_record_task_frame",
        "detection_record",
        ["task_id", "frame_index"],
    )
    op.create_index(
        "ix_detection_record_track_id",
        "detection_record",
        ["task_id", "track_id"],
    )

    op.create_table(
        "alarm_record",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("task_id", sa.BigInteger(), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("event_key", sa.String(length=150), nullable=False),
        sa.Column("track_id", sa.BigInteger(), nullable=False),
        sa.Column("alarm_type", sa.String(length=50), nullable=False),
        sa.Column("class_name", sa.String(length=50), nullable=False),
        sa.Column(
            "confidence",
            sa.Numeric(precision=5, scale=4),
            nullable=False,
        ),
        sa.Column("bbox", sa.JSON(), nullable=True),
        sa.Column("image_path", sa.String(length=500), nullable=True),
        sa.Column("alarm_time", sa.DateTime(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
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
        sa.UniqueConstraint(
            "event_key",
            name="uq_alarm_record_event_key",
        ),
    )
    op.create_index("ix_alarm_record_task_id", "alarm_record", ["task_id"])
    op.create_index("ix_alarm_record_source_id", "alarm_record", ["source_id"])
    op.create_index(
        "ix_alarm_record_alarm_time",
        "alarm_record",
        ["alarm_time"],
    )
    op.create_index("ix_alarm_record_status", "alarm_record", ["status"])

    op.create_table(
        "alarm_handle_record",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("alarm_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("old_status", sa.String(length=20), nullable=False),
        sa.Column("new_status", sa.String(length=20), nullable=False),
        sa.Column("handle_remark", sa.String(length=500), nullable=True),
        sa.Column("handle_time", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["alarm_id"],
            ["alarm_record.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["sys_user.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_alarm_handle_alarm_id",
        "alarm_handle_record",
        ["alarm_id"],
    )
    op.create_index(
        "ix_alarm_handle_time",
        "alarm_handle_record",
        ["handle_time"],
    )

    op.create_table(
        "system_setting",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("config_key", sa.String(length=100), nullable=False),
        sa.Column("config_value", sa.JSON(), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("updated_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["sys_user.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "config_key",
            name="uq_system_setting_config_key",
        ),
    )


def downgrade() -> None:
    op.drop_table("system_setting")
    op.drop_index("ix_alarm_handle_time", table_name="alarm_handle_record")
    op.drop_index(
        "ix_alarm_handle_alarm_id",
        table_name="alarm_handle_record",
    )
    op.drop_table("alarm_handle_record")
    op.drop_index("ix_alarm_record_status", table_name="alarm_record")
    op.drop_index("ix_alarm_record_alarm_time", table_name="alarm_record")
    op.drop_index("ix_alarm_record_source_id", table_name="alarm_record")
    op.drop_index("ix_alarm_record_task_id", table_name="alarm_record")
    op.drop_table("alarm_record")
    op.drop_index(
        "ix_detection_record_track_id",
        table_name="detection_record",
    )
    op.drop_index(
        "ix_detection_record_task_frame",
        table_name="detection_record",
    )
    op.drop_table("detection_record")
    op.drop_index("ix_detection_task_created_at", table_name="detection_task")
    op.drop_index("ix_detection_task_status", table_name="detection_task")
    op.drop_index("ix_detection_task_source_id", table_name="detection_task")
    op.drop_table("detection_task")
    op.drop_index("ix_video_source_device_id", table_name="video_source")
    op.drop_index("ix_video_source_status", table_name="video_source")
    op.drop_index("ix_video_source_type", table_name="video_source")
    op.drop_table("video_source")
    op.drop_index("ix_device_type", table_name="device")
    op.drop_index("ix_device_status", table_name="device")
    op.drop_table("device")
    op.drop_index("ix_sys_user_username", table_name="sys_user")
    op.drop_table("sys_user")

