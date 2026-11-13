"""Give checklist steps stable codes without losing their progress."""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("checklist_steps", sa.Column("step_code", sa.String(100), nullable=True))
    # Связываем ранее загруженные SQL-шаги с кодами первоначальных JSON-файлов
    codes = {
        "organizational": ["chats", "confluence_access", "jira_access", "curator_meetings", "meeting_notes", "team_documents"],
        "backend": ["agile", "development_principles", "request_tools", "zero_bug_policy", "observer_pattern"],
    }
    connection = op.get_bind()
    for checklist_type, suffixes in codes.items():
        for number, suffix in enumerate(suffixes, 1):
            connection.execute(sa.text("""
                UPDATE checklist_steps s SET step_code = :code
                FROM checklists c WHERE s.checklist_id = c.checklist_id
                AND c.type = :type AND s.step_number = :number
            """), {"code": f"{checklist_type}_{suffix}", "type": checklist_type, "number": number})
    op.execute("UPDATE checklist_steps SET step_code = 'legacy_' || step_id::text WHERE step_code IS NULL")
    op.alter_column("checklist_steps", "step_code", nullable=False)
    op.create_unique_constraint("uq_checklist_steps_code", "checklist_steps", ["step_code"])
    # Проверяем порядок в конце транзакции, чтобы разрешить перестановку шагов
    op.drop_constraint("uq_checklist_steps_number", "checklist_steps", type_="unique")
    op.create_unique_constraint("uq_checklist_steps_number", "checklist_steps", ["checklist_id", "step_number"], deferrable=True, initially="DEFERRED")


def downgrade():
    op.drop_constraint("uq_checklist_steps_number", "checklist_steps", type_="unique")
    op.create_unique_constraint("uq_checklist_steps_number", "checklist_steps", ["checklist_id", "step_number"])
    op.drop_constraint("uq_checklist_steps_code", "checklist_steps", type_="unique")
    op.drop_column("checklist_steps", "step_code")
