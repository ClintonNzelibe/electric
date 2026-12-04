"""Rename the company displayed in site settings."""

from alembic import op
import sqlalchemy as sa


revision = "8f13c2b7a6d4"
down_revision = "332e397fc908"
branch_labels = None
depends_on = None

settings = sa.table(
    "settings", sa.column("id", sa.Integer), sa.column("company_name", sa.String)
)
old_names = ("Power House Decor", "Powerhouse Tech & Decor", "Powerhouse Decor")
new_name = "Ekenedilichukwu Global Concept"


def upgrade():
    op.execute(
        settings.update()
        .where(settings.c.id == 1, sa.func.trim(settings.c.company_name).in_(old_names))
        .values(company_name=new_name)
    )


def downgrade():
    op.execute(
        settings.update()
        .where(settings.c.id == 1, settings.c.company_name == new_name)
        .values(company_name="Powerhouse Tech & Decor")
    )
