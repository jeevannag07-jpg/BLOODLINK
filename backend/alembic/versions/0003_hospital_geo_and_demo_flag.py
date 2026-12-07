"""Add hospital latitude, longitude, and is_demo columns.

Revision ID: 0003_hospital_geo_and_demo_flag
Revises: 0002_complete_domain_schema
Create Date: 2026-12-04 20:22:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_hospital_geo_and_demo_flag"
down_revision: Union[str, None] = "0002_complete_domain_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("hospitals", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("hospitals", sa.Column("longitude", sa.Float(), nullable=True))
    op.add_column(
        "hospitals",
        sa.Column(
            "is_demo",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.create_index("ix_hospitals_is_demo", "hospitals", ["is_demo"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_hospitals_is_demo", table_name="hospitals")
    op.drop_column("hospitals", "is_demo")
    op.drop_column("hospitals", "longitude")
    op.drop_column("hospitals", "latitude")
