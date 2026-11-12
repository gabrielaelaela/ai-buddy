"""Keep only not_started and completed step statuses."""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # Незавершённые шаги сохраняем как невыполненные
    op.execute("""
        LOCK TABLE user_step_progress IN ACCESS EXCLUSIVE MODE;
        UPDATE user_step_progress SET status = 'not_started'
        WHERE status = 'in_progress';
    """)
    op.drop_constraint("ck_user_step_progress_status", "user_step_progress", type_="check")
    op.create_check_constraint(
        "ck_user_step_progress_status", "user_step_progress",
        "status IN ('not_started', 'completed')",
    )


def downgrade():
    # Возвращаем допустимый статус, но прежние значения in_progress не восстанавливаем
    op.drop_constraint("ck_user_step_progress_status", "user_step_progress", type_="check")
    op.create_check_constraint(
        "ck_user_step_progress_status", "user_step_progress",
        "status IN ('not_started', 'in_progress', 'completed')",
    )
