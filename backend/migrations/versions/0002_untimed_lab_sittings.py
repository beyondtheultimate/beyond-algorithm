"""Allow untimed lab sittings."""
from alembic import op

revision='0002_untimed_lab_sittings'
down_revision='0001_initial'
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table('quiz_sittings') as batch:
        batch.alter_column('deadline_at',nullable=True)

def downgrade():
    with op.batch_alter_table('quiz_sittings') as batch:
        batch.alter_column('deadline_at',nullable=False)
