"""Add video source checksum.

Revision ID: 0002_video_checksum
Revises: 0001_initial
Create Date: 2026-11-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_video_checksum"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "video_source",
        sa.Column("checksum_sha256", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("video_source", "checksum_sha256")

