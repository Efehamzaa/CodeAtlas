"""analysis_reports tablosu

Revision ID: 3c1f0a2d9e47
Revises: b68ceff77640
Create Date: 2026-12-22 12:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "3c1f0a2d9e47"
down_revision: Union[str, Sequence[str], None] = "b68ceff77640"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "analysis_reports",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("repo_url", sa.String(500), nullable=False),
        sa.Column("repo_name", sa.String(200), nullable=False),
        sa.Column("owner", sa.String(200), nullable=False),
        sa.Column("risk_score", sa.Integer, nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("finding_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("report", sa.JSON, nullable=False),
    )
    op.create_index("ix_analysis_reports_repo_url", "analysis_reports", ["repo_url"])
    op.create_index("ix_analysis_reports_created_at", "analysis_reports", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_analysis_reports_created_at", "analysis_reports")
    op.drop_index("ix_analysis_reports_repo_url", "analysis_reports")
    op.drop_table("analysis_reports")
