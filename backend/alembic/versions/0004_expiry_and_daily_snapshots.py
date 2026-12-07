"""Add idempotent EXPIRE audit support and inventory_daily_snapshots table.

Revision ID: 0004_expiry_and_daily_snapshots
Revises: 0003_hospital_geo_and_demo_flag
Create Date: 2026-12-05 20:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_expiry_and_daily_snapshots"
down_revision: Union[str, None] = "0003_hospital_geo_and_demo_flag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("inventory_audit_logs") as batch_op:
        batch_op.alter_column(
            "actor_id",
            existing_type=sa.Integer(),
            nullable=True,
        )

    op.create_index(
        "uq_inventory_audit_expire",
        "inventory_audit_logs",
        ["inventory_id"],
        unique=True,
        sqlite_where=sa.text("action = 'EXPIRE'"),
        postgresql_where=sa.text("action = 'EXPIRE'"),
    )

    op.create_table(
        "inventory_daily_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "hospital_id",
            sa.Integer(),
            sa.ForeignKey("hospitals.id"),
            nullable=False,
        ),
        sa.Column("blood_group", sa.String(length=3), nullable=False),
        sa.Column("component", sa.String(length=30), nullable=False),
        sa.Column("available_units", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reserved_units", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("expiring_72h_units", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("fulfilled_units_day", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("expired_units_day", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "hospital_id",
            "blood_group",
            "component",
            "snapshot_date",
            name="uq_snapshot_hospital_group_comp_date",
        ),
        sa.CheckConstraint("available_units >= 0", name="check_snapshot_available_non_neg"),
        sa.CheckConstraint("reserved_units >= 0", name="check_snapshot_reserved_non_neg"),
        sa.CheckConstraint("expiring_72h_units >= 0", name="check_snapshot_expiring_non_neg"),
        sa.CheckConstraint("fulfilled_units_day >= 0", name="check_snapshot_fulfilled_non_neg"),
        sa.CheckConstraint("expired_units_day >= 0", name="check_snapshot_expired_non_neg"),
    )
    op.create_index(
        "ix_inventory_daily_snapshots_snapshot_date",
        "inventory_daily_snapshots",
        ["snapshot_date"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_daily_snapshots_hospital_id",
        "inventory_daily_snapshots",
        ["hospital_id"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_daily_snapshots_blood_group",
        "inventory_daily_snapshots",
        ["blood_group"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_daily_snapshots_component",
        "inventory_daily_snapshots",
        ["component"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_daily_snapshots_is_demo",
        "inventory_daily_snapshots",
        ["is_demo"],
        unique=False,
    )
    op.create_index(
        "ix_snapshot_date_group_comp",
        "inventory_daily_snapshots",
        ["snapshot_date", "blood_group", "component"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_snapshot_date_group_comp", table_name="inventory_daily_snapshots")
    op.drop_index("ix_inventory_daily_snapshots_is_demo", table_name="inventory_daily_snapshots")
    op.drop_index("ix_inventory_daily_snapshots_component", table_name="inventory_daily_snapshots")
    op.drop_index("ix_inventory_daily_snapshots_blood_group", table_name="inventory_daily_snapshots")
    op.drop_index("ix_inventory_daily_snapshots_hospital_id", table_name="inventory_daily_snapshots")
    op.drop_index("ix_inventory_daily_snapshots_snapshot_date", table_name="inventory_daily_snapshots")
    op.drop_table("inventory_daily_snapshots")

    op.drop_index("uq_inventory_audit_expire", table_name="inventory_audit_logs")
    with op.batch_alter_table("inventory_audit_logs") as batch_op:
        batch_op.alter_column(
            "actor_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
