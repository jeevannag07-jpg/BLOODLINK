"""Add inventory_batch_donations lineage table.

Revision ID: 0005_inventory_batch_donations
Revises: 0004_expiry_and_daily_snapshots
Create Date: 2026-12-05 20:56:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_inventory_batch_donations"
down_revision: Union[str, None] = "0004_expiry_and_daily_snapshots"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "inventory_batch_donations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "inventory_id",
            sa.Integer(),
            sa.ForeignKey("blood_inventory.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "donation_id",
            sa.Integer(),
            sa.ForeignKey("donation_records.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("units_allocated", sa.Integer(), nullable=False),
        sa.Column(
            "created_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "inventory_id",
            "donation_id",
            name="uq_inventory_batch_donation",
        ),
        sa.CheckConstraint(
            "units_allocated > 0",
            name="check_units_allocated_positive",
        ),
    )
    op.create_index(
        "ix_inventory_batch_donations_inventory_id",
        "inventory_batch_donations",
        ["inventory_id"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_batch_donations_donation_id",
        "inventory_batch_donations",
        ["donation_id"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_batch_donations_created_by",
        "inventory_batch_donations",
        ["created_by"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_inventory_batch_donations_created_by",
        table_name="inventory_batch_donations",
    )
    op.drop_index(
        "ix_inventory_batch_donations_donation_id",
        table_name="inventory_batch_donations",
    )
    op.drop_index(
        "ix_inventory_batch_donations_inventory_id",
        table_name="inventory_batch_donations",
    )
    op.drop_table("inventory_batch_donations")
