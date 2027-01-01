"""Merge analytics and session revision heads.

Revision ID: 0007_merge_heads
Revises: 0006_analytics_events, 0006_allow_session_replays
"""
from collections.abc import Sequence

revision: str = "0007_merge_heads"
down_revision: str | Sequence[str] | None = (
    "0006_analytics_events",
    "0006_allow_session_replays",
)
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
