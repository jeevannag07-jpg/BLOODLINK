"""Complete BLOODLINK domain schema, constraints, audit trails, and notifications.

Revision ID: 0002_complete_domain_schema
Revises: 0001_initial_schema
Create Date: 2026-12-02 00:10:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_complete_domain_schema"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    user_indexes = {i["name"] for i in inspector.get_indexes("users")}
    if "hospital_id" not in user_cols or "updated_at" not in user_cols:
        with op.batch_alter_table("users") as batch_op:
            if "hospital_id" not in user_cols:
                batch_op.add_column(sa.Column("hospital_id", sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    "fk_users_hospital_id", "hospitals", ["hospital_id"], ["id"]
                )
            if "updated_at" not in user_cols:
                batch_op.add_column(
                    sa.Column(
                        "updated_at",
                        sa.DateTime(timezone=True),
                        server_default=sa.text("CURRENT_TIMESTAMP"),
                        nullable=False,
                    )
                )
            if "ix_users_hospital_id" not in user_indexes:
                batch_op.create_index("ix_users_hospital_id", ["hospital_id"], unique=False)
            if "ix_users_role" not in user_indexes:
                batch_op.create_index("ix_users_role", ["role"], unique=False)

    hosp_cols = {c["name"] for c in inspector.get_columns("hospitals")}
    hosp_indexes = {i["name"] for i in inspector.get_indexes("hospitals")}
    if "verification_status" not in hosp_cols:
        with op.batch_alter_table("hospitals") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "verification_status",
                    sa.String(length=20),
                    server_default="PENDING",
                    nullable=False,
                )
            )
            if "verified_by" not in hosp_cols:
                batch_op.add_column(sa.Column("verified_by", sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    "fk_hospitals_verified_by", "users", ["verified_by"], ["id"]
                )
            if "verified_at" not in hosp_cols:
                batch_op.add_column(
                    sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True)
                )
            if "rejection_reason" not in hosp_cols:
                batch_op.add_column(sa.Column("rejection_reason", sa.Text(), nullable=True))
            if "updated_at" not in hosp_cols:
                batch_op.add_column(
                    sa.Column(
                        "updated_at",
                        sa.DateTime(timezone=True),
                        server_default=sa.text("CURRENT_TIMESTAMP"),
                        nullable=False,
                    )
                )
            if "ix_hospitals_city" not in hosp_indexes:
                batch_op.create_index("ix_hospitals_city", ["city"], unique=False)
            if "ix_hospitals_pincode" not in hosp_indexes:
                batch_op.create_index("ix_hospitals_pincode", ["pincode"], unique=False)
            if "ix_hospitals_verification_status" not in hosp_indexes:
                batch_op.create_index(
                    "ix_hospitals_verification_status",
                    ["verification_status"],
                    unique=False,
                )
            if "ix_hospitals_is_verified" not in hosp_indexes:
                batch_op.create_index(
                    "ix_hospitals_is_verified", ["is_verified"], unique=False
                )

    inv_cols = {c["name"] for c in inspector.get_columns("blood_inventory")}
    inv_checks = {c["name"] for c in inspector.get_check_constraints("blood_inventory")}
    inv_indexes = {i["name"] for i in inspector.get_indexes("blood_inventory")}
    if "is_archived" not in inv_cols or "check_reserved_plus_expired_lte_total" not in inv_checks:
        with op.batch_alter_table("blood_inventory") as batch_op:
            for old_ck in (
                "check_units_total_positive",
                "check_reserved_units",
                "check_expired_units",
            ):
                if old_ck in inv_checks:
                    batch_op.drop_constraint(old_ck, type_="check")

            if "is_archived" not in inv_cols:
                batch_op.add_column(
                    sa.Column(
                        "is_archived",
                        sa.Boolean(),
                        server_default=sa.false(),
                        nullable=False,
                    )
                )
            if "archived_at" not in inv_cols:
                batch_op.add_column(
                    sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True)
                )
            if "archived_by" not in inv_cols:
                batch_op.add_column(sa.Column("archived_by", sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    "fk_blood_inventory_archived_by", "users", ["archived_by"], ["id"]
                )
            if "created_by" not in inv_cols:
                batch_op.add_column(sa.Column("created_by", sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    "fk_blood_inventory_created_by", "users", ["created_by"], ["id"]
                )
            if "updated_by" not in inv_cols:
                batch_op.add_column(sa.Column("updated_by", sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    "fk_blood_inventory_updated_by", "users", ["updated_by"], ["id"]
                )

            if "check_units_total_non_negative" not in inv_checks:
                batch_op.create_check_constraint(
                    "check_units_total_non_negative", "units_total >= 0"
                )
            if "check_reserved_units_non_negative" not in inv_checks:
                batch_op.create_check_constraint(
                    "check_reserved_units_non_negative", "units_reserved >= 0"
                )
            if "check_expired_units_non_negative" not in inv_checks:
                batch_op.create_check_constraint(
                    "check_expired_units_non_negative", "units_expired >= 0"
                )
            if "check_reserved_plus_expired_lte_total" not in inv_checks:
                batch_op.create_check_constraint(
                    "check_reserved_plus_expired_lte_total",
                    "units_reserved + units_expired <= units_total",
                )

            if "ix_blood_inventory_blood_group" not in inv_indexes:
                batch_op.create_index(
                    "ix_blood_inventory_blood_group", ["blood_group"], unique=False
                )
            if "ix_blood_inventory_component" not in inv_indexes:
                batch_op.create_index(
                    "ix_blood_inventory_component", ["component"], unique=False
                )
            if "ix_blood_inventory_expires_at" not in inv_indexes:
                batch_op.create_index(
                    "ix_blood_inventory_expires_at", ["expires_at"], unique=False
                )
            if "ix_blood_inventory_is_archived" not in inv_indexes:
                batch_op.create_index(
                    "ix_blood_inventory_is_archived", ["is_archived"], unique=False
                )
            if "ix_inventory_lookup" not in inv_indexes:
                batch_op.create_index(
                    "ix_inventory_lookup",
                    ["hospital_id", "blood_group", "component", "expires_at"],
                    unique=False,
                )

    req_cols = {c["name"] for c in inspector.get_columns("blood_requests")}
    if "reviewed_by" not in req_cols:
        with op.batch_alter_table("blood_requests") as batch_op:
            batch_op.add_column(sa.Column("reviewed_by", sa.Integer(), nullable=True))
            batch_op.add_column(
                sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True)
            )
            batch_op.add_column(sa.Column("review_notes", sa.Text(), nullable=True))
            batch_op.create_foreign_key(
                "fk_blood_requests_reviewed_by", "users", ["reviewed_by"], ["id"]
            )

    if "hospital_staff_invitations" not in existing_tables:
        op.create_table(
            "hospital_staff_invitations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("hospital_id", sa.Integer(), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("invited_by", sa.Integer(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("accepted_user_id", sa.Integer(), nullable=True),
            sa.Column("is_revoked", sa.Boolean(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["accepted_user_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"]),
            sa.ForeignKeyConstraint(["invited_by"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_hospital_staff_invitations_id",
            "hospital_staff_invitations",
            ["id"],
            unique=False,
        )
        op.create_index(
            "ix_hospital_staff_invitations_hospital_id",
            "hospital_staff_invitations",
            ["hospital_id"],
            unique=False,
        )
        op.create_index(
            "ix_hospital_staff_invitations_email",
            "hospital_staff_invitations",
            ["email"],
            unique=False,
        )
        op.create_index(
            "ix_hospital_staff_invitations_token_hash",
            "hospital_staff_invitations",
            ["token_hash"],
            unique=True,
        )

    if "donor_profiles" not in existing_tables:
        op.create_table(
            "donor_profiles",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("blood_group", sa.String(length=3), nullable=False),
            sa.Column("city", sa.String(length=100), nullable=False),
            sa.Column("state", sa.String(length=100), nullable=False),
            sa.Column("pincode", sa.String(length=10), nullable=False),
            sa.Column("address", sa.String(length=300), nullable=True),
            sa.Column("is_available", sa.Boolean(), nullable=False),
            sa.Column("last_donation_date", sa.Date(), nullable=True),
            sa.Column("medically_eligible", sa.Boolean(), nullable=False),
            sa.Column("eligibility_verified_by", sa.Integer(), nullable=True),
            sa.Column(
                "eligibility_verified_at", sa.DateTime(timezone=True), nullable=True
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["eligibility_verified_by"], ["users.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_donor_profiles_id", "donor_profiles", ["id"], unique=False)
        op.create_index(
            "ix_donor_profiles_user_id", "donor_profiles", ["user_id"], unique=True
        )
        op.create_index(
            "ix_donor_profiles_blood_group",
            "donor_profiles",
            ["blood_group"],
            unique=False,
        )
        op.create_index("ix_donor_profiles_city", "donor_profiles", ["city"], unique=False)
        op.create_index(
            "ix_donor_profiles_pincode", "donor_profiles", ["pincode"], unique=False
        )
        op.create_index(
            "ix_donor_profiles_is_available",
            "donor_profiles",
            ["is_available"],
            unique=False,
        )

    if "donation_records" not in existing_tables:
        op.create_table(
            "donation_records",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("donor_id", sa.Integer(), nullable=False),
            sa.Column("hospital_id", sa.Integer(), nullable=False),
            sa.Column("donation_date", sa.DateTime(timezone=True), nullable=False),
            sa.Column("blood_group", sa.String(length=3), nullable=False),
            sa.Column("component", sa.String(length=30), nullable=False),
            sa.Column("units_donated", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False),
            sa.Column("verified_by", sa.Integer(), nullable=True),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.CheckConstraint("units_donated > 0", name="check_units_donated_positive"),
            sa.ForeignKeyConstraint(["donor_id"], ["donor_profiles.id"]),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"]),
            sa.ForeignKeyConstraint(["verified_by"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_donation_records_id", "donation_records", ["id"], unique=False
        )
        op.create_index(
            "ix_donation_records_donor_id",
            "donation_records",
            ["donor_id"],
            unique=False,
        )
        op.create_index(
            "ix_donation_records_hospital_id",
            "donation_records",
            ["hospital_id"],
            unique=False,
        )
        op.create_index(
            "ix_donation_records_status", "donation_records", ["status"], unique=False
        )

    if "inventory_audit_logs" not in existing_tables:
        op.create_table(
            "inventory_audit_logs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("inventory_id", sa.Integer(), nullable=False),
            sa.Column("hospital_id", sa.Integer(), nullable=False),
            sa.Column("actor_id", sa.Integer(), nullable=False),
            sa.Column("action", sa.String(length=30), nullable=False),
            sa.Column("delta_total", sa.Integer(), nullable=False),
            sa.Column("delta_reserved", sa.Integer(), nullable=False),
            sa.Column("delta_expired", sa.Integer(), nullable=False),
            sa.Column("units_total_after", sa.Integer(), nullable=False),
            sa.Column("units_reserved_after", sa.Integer(), nullable=False),
            sa.Column("units_expired_after", sa.Integer(), nullable=False),
            sa.Column("reason", sa.String(length=300), nullable=True),
            sa.Column("reference_request_id", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"]),
            sa.ForeignKeyConstraint(["inventory_id"], ["blood_inventory.id"]),
            sa.ForeignKeyConstraint(["reference_request_id"], ["blood_requests.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_inventory_audit_logs_id", "inventory_audit_logs", ["id"], unique=False
        )
        op.create_index(
            "ix_inventory_audit_logs_inventory_id",
            "inventory_audit_logs",
            ["inventory_id"],
            unique=False,
        )
        op.create_index(
            "ix_inventory_audit_logs_hospital_id",
            "inventory_audit_logs",
            ["hospital_id"],
            unique=False,
        )
        op.create_index(
            "ix_inventory_audit_logs_actor_id",
            "inventory_audit_logs",
            ["actor_id"],
            unique=False,
        )
        op.create_index(
            "ix_inventory_audit_logs_action",
            "inventory_audit_logs",
            ["action"],
            unique=False,
        )

    if "blood_request_reservations" not in existing_tables:
        op.create_table(
            "blood_request_reservations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("request_id", sa.Integer(), nullable=False),
            sa.Column("inventory_id", sa.Integer(), nullable=False),
            sa.Column("units_reserved", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.CheckConstraint(
                "units_reserved > 0", name="check_allocation_units_positive"
            ),
            sa.ForeignKeyConstraint(["inventory_id"], ["blood_inventory.id"]),
            sa.ForeignKeyConstraint(["request_id"], ["blood_requests.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_blood_request_reservations_id",
            "blood_request_reservations",
            ["id"],
            unique=False,
        )
        op.create_index(
            "ix_blood_request_reservations_request_id",
            "blood_request_reservations",
            ["request_id"],
            unique=False,
        )
        op.create_index(
            "ix_blood_request_reservations_inventory_id",
            "blood_request_reservations",
            ["inventory_id"],
            unique=False,
        )
        op.create_index(
            "ix_blood_request_reservations_status",
            "blood_request_reservations",
            ["status"],
            unique=False,
        )

    if "blood_request_status_history" not in existing_tables:
        op.create_table(
            "blood_request_status_history",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("request_id", sa.Integer(), nullable=False),
            sa.Column("from_status", sa.String(length=30), nullable=True),
            sa.Column("to_status", sa.String(length=30), nullable=False),
            sa.Column("changed_by", sa.Integer(), nullable=False),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["changed_by"], ["users.id"]),
            sa.ForeignKeyConstraint(["request_id"], ["blood_requests.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_blood_request_status_history_id",
            "blood_request_status_history",
            ["id"],
            unique=False,
        )
        op.create_index(
            "ix_blood_request_status_history_request_id",
            "blood_request_status_history",
            ["request_id"],
            unique=False,
        )

    if "notifications" not in existing_tables:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("event_type", sa.String(length=50), nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("message", sa.String(length=500), nullable=False),
            sa.Column("reference_type", sa.String(length=50), nullable=True),
            sa.Column("reference_id", sa.Integer(), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_notifications_id", "notifications", ["id"], unique=False)
        op.create_index(
            "ix_notifications_user_id", "notifications", ["user_id"], unique=False
        )
        op.create_index(
            "ix_notifications_event_type",
            "notifications",
            ["event_type"],
            unique=False,
        )
        op.create_index(
            "ix_notifications_is_read", "notifications", ["is_read"], unique=False
        )

    if "audit_logs" not in existing_tables:
        op.create_table(
            "audit_logs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("actor_id", sa.Integer(), nullable=True),
            sa.Column("actor_role", sa.String(length=30), nullable=True),
            sa.Column("action", sa.String(length=60), nullable=False),
            sa.Column("entity_type", sa.String(length=50), nullable=False),
            sa.Column("entity_id", sa.Integer(), nullable=True),
            sa.Column("hospital_id", sa.Integer(), nullable=True),
            sa.Column("details", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["actor_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_audit_logs_id", "audit_logs", ["id"], unique=False)
        op.create_index(
            "ix_audit_logs_actor_id", "audit_logs", ["actor_id"], unique=False
        )
        op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)
        op.create_index(
            "ix_audit_logs_entity_type", "audit_logs", ["entity_type"], unique=False
        )
        op.create_index(
            "ix_audit_logs_hospital_id", "audit_logs", ["hospital_id"], unique=False
        )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("notifications")
    op.drop_table("blood_request_status_history")
    op.drop_table("blood_request_reservations")
    op.drop_table("inventory_audit_logs")
    op.drop_table("donation_records")
    op.drop_table("donor_profiles")
    op.drop_table("hospital_staff_invitations")

    with op.batch_alter_table("blood_requests") as batch_op:
        batch_op.drop_constraint("fk_blood_requests_reviewed_by", type_="foreignkey")
        batch_op.drop_column("review_notes")
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("reviewed_by")

    with op.batch_alter_table("blood_inventory") as batch_op:
        batch_op.drop_index("ix_inventory_lookup")
        batch_op.drop_index("ix_blood_inventory_is_archived")
        batch_op.drop_index("ix_blood_inventory_expires_at")
        batch_op.drop_index("ix_blood_inventory_component")
        batch_op.drop_index("ix_blood_inventory_blood_group")
        batch_op.drop_constraint("check_reserved_plus_expired_lte_total", type_="check")
        batch_op.drop_constraint("check_expired_units_non_negative", type_="check")
        batch_op.drop_constraint("check_reserved_units_non_negative", type_="check")
        batch_op.drop_constraint("check_units_total_non_negative", type_="check")
        batch_op.drop_constraint("fk_blood_inventory_updated_by", type_="foreignkey")
        batch_op.drop_constraint("fk_blood_inventory_created_by", type_="foreignkey")
        batch_op.drop_constraint("fk_blood_inventory_archived_by", type_="foreignkey")
        batch_op.drop_column("updated_by")
        batch_op.drop_column("created_by")
        batch_op.drop_column("archived_by")
        batch_op.drop_column("archived_at")
        batch_op.drop_column("is_archived")
        batch_op.create_check_constraint("check_units_total_positive", "units_total > 0")
        batch_op.create_check_constraint(
            "check_reserved_units",
            "units_reserved >= 0 AND units_reserved <= units_total",
        )
        batch_op.create_check_constraint(
            "check_expired_units",
            "units_expired >= 0 AND units_expired <= units_total",
        )

    with op.batch_alter_table("hospitals") as batch_op:
        batch_op.drop_index("ix_hospitals_is_verified")
        batch_op.drop_index("ix_hospitals_verification_status")
        batch_op.drop_index("ix_hospitals_pincode")
        batch_op.drop_index("ix_hospitals_city")
        batch_op.drop_constraint("fk_hospitals_verified_by", type_="foreignkey")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("rejection_reason")
        batch_op.drop_column("verified_at")
        batch_op.drop_column("verified_by")
        batch_op.drop_column("verification_status")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index("ix_users_role")
        batch_op.drop_index("ix_users_hospital_id")
        batch_op.drop_constraint("fk_users_hospital_id", type_="foreignkey")
        batch_op.drop_column("updated_at")
        batch_op.drop_column("hospital_id")
