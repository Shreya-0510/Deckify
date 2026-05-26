"""semantic template inference metadata

Revision ID: 20260228_01
Revises:
Create Date: 2026-02-28
"""

from alembic import op
import sqlalchemy as sa


revision = "20260228_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("template_slides", sa.Column("title_confidence", sa.Float(), nullable=True, server_default="0"))
    op.add_column("template_slides", sa.Column("type_confidence", sa.Float(), nullable=True, server_default="0"))
    op.add_column("template_slides", sa.Column("type_candidates", sa.JSON(), nullable=True))

    op.execute("UPDATE template_slides SET title_confidence = 0 WHERE title_confidence IS NULL")
    op.execute("UPDATE template_slides SET type_confidence = 0 WHERE type_confidence IS NULL")

    op.alter_column("template_slides", "title_confidence", nullable=False)
    op.alter_column("template_slides", "type_confidence", nullable=False)

    op.add_column("template_placeholders", sa.Column("semantic_role", sa.String(length=64), nullable=True))
    op.add_column("template_placeholders", sa.Column("role_confidence", sa.Float(), nullable=True, server_default="0"))
    op.add_column("template_placeholders", sa.Column("source_hint", sa.Text(), nullable=True))

    op.add_column("template_placeholders", sa.Column("chart_type", sa.String(length=64), nullable=True))
    op.add_column("template_placeholders", sa.Column("series_count", sa.Integer(), nullable=True))
    op.add_column("template_placeholders", sa.Column("axes_expectation", sa.String(length=64), nullable=True))

    op.add_column("template_placeholders", sa.Column("table_rows", sa.Integer(), nullable=True))
    op.add_column("template_placeholders", sa.Column("table_columns", sa.Integer(), nullable=True))
    op.add_column("template_placeholders", sa.Column("table_has_header", sa.Boolean(), nullable=True))

    op.execute("UPDATE template_placeholders SET role_confidence = 0 WHERE role_confidence IS NULL")
    op.alter_column("template_placeholders", "role_confidence", nullable=False)


def downgrade() -> None:
    op.drop_column("template_placeholders", "table_has_header")
    op.drop_column("template_placeholders", "table_columns")
    op.drop_column("template_placeholders", "table_rows")
    op.drop_column("template_placeholders", "axes_expectation")
    op.drop_column("template_placeholders", "series_count")
    op.drop_column("template_placeholders", "chart_type")
    op.drop_column("template_placeholders", "source_hint")
    op.drop_column("template_placeholders", "role_confidence")
    op.drop_column("template_placeholders", "semantic_role")

    op.drop_column("template_slides", "type_candidates")
    op.drop_column("template_slides", "type_confidence")
    op.drop_column("template_slides", "title_confidence")
