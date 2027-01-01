"""Add authentication, users, interests, and couples.

Revision ID: 0002_auth_users_couples
Revises: 0001_initial
"""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_auth_users_couples"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    uuid_type = postgresql.UUID(as_uuid=True)
    timestamp = sa.DateTime(timezone=True)
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=80), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", uuid_type, nullable=False),
        sa.Column("created_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)

    op.create_table(
        "interests",
        sa.Column("slug", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("id", uuid_type, nullable=False),
        sa.Column("created_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_interests_slug", "interests", ["slug"], unique=True)
    interest_rows = [
        ("travel", "Travel"),
        ("food", "Food"),
        ("movies", "Movies"),
        ("music", "Music"),
        ("adventure", "Adventure"),
        ("photography", "Photography"),
        ("sports", "Sports"),
    ]
    op.bulk_insert(
        sa.table(
            "interests",
            sa.column("id", uuid_type),
            sa.column("slug", sa.String),
            sa.column("name", sa.String),
            sa.column("created_at", timestamp),
            sa.column("updated_at", timestamp),
        ),
        [
            {
                "id": uuid4(),
                "slug": slug,
                "name": name,
                "created_at": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
            }
            for slug, name in interest_rows
        ],
    )

    op.create_table(
        "couples",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("invite_code", sa.String(length=32), nullable=False),
        sa.Column("id", uuid_type, nullable=False),
        sa.Column("created_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_couples_invite_code", "couples", ["invite_code"], unique=True)
    op.create_table(
        "user_interests",
        sa.Column("user_id", uuid_type, nullable=False),
        sa.Column("interest_id", uuid_type, nullable=False),
        sa.Column("id", uuid_type, nullable=False),
        sa.Column("created_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["interest_id"], ["interests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "interest_id", name="uq_user_interest"),
    )
    op.create_table(
        "couple_members",
        sa.Column("couple_id", uuid_type, nullable=False),
        sa.Column("user_id", uuid_type, nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("joined_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("id", uuid_type, nullable=False),
        sa.Column("created_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", timestamp, server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["couple_id"], ["couples.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("couple_id", "user_id", name="uq_couple_member_pair"),
    )
    op.create_index("ix_couple_members_couple_id", "couple_members", ["couple_id"], unique=False)
    op.create_index("ix_couple_members_user_id", "couple_members", ["user_id"], unique=False)
    op.create_index(
        "uq_couple_members_active_user",
        "couple_members",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_active"),
    )
    op.execute(
        """
        CREATE FUNCTION enforce_couple_member_limit() RETURNS trigger AS $$
        BEGIN
            IF NEW.is_active THEN
                PERFORM 1 FROM couples WHERE id = NEW.couple_id FOR UPDATE;
                IF (
                    SELECT count(*) FROM couple_members
                    WHERE couple_id = NEW.couple_id AND is_active
                      AND (TG_OP = 'INSERT' OR id <> OLD.id)
                ) >= 2 THEN
                    RAISE EXCEPTION 'couple already has two active members'
                        USING ERRCODE = '23514', CONSTRAINT = 'ck_couple_max_two_active_members';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_couple_member_limit
        BEFORE INSERT OR UPDATE OF couple_id, is_active ON couple_members
        FOR EACH ROW EXECUTE FUNCTION enforce_couple_member_limit();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_couple_member_limit ON couple_members")
    op.execute("DROP FUNCTION enforce_couple_member_limit()")
    op.drop_index("uq_couple_members_active_user", table_name="couple_members")
    op.drop_index("ix_couple_members_user_id", table_name="couple_members")
    op.drop_index("ix_couple_members_couple_id", table_name="couple_members")
    op.drop_table("couple_members")
    op.drop_table("user_interests")
    op.drop_index("ix_couples_invite_code", table_name="couples")
    op.drop_table("couples")
    op.drop_index("ix_interests_slug", table_name="interests")
    op.drop_table("interests")
    op.drop_index("uq_users_email_lower", table_name="users")
    op.drop_table("users")
