"""complete features: request history, consent log, crawl runs, competitors

Only adds tables that are missing. No existing table or row is changed.
"""
from alembic import op

from app.db import Base

revision = "7a1f0c2d9b10"
down_revision = "43c4b694d97a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    pass  # never drop tables that may hold student records
