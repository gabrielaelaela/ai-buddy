"""Replace period labels with a duration value and unit."""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    # Не теряем неизвестные сроки: при неподдерживаемом формате отменяем миграцию
    op.execute("""
        LOCK TABLE checklist_steps IN ACCESS EXCLUSIVE MODE;
        DO $$ BEGIN
            IF EXISTS (SELECT FROM checklist_steps
                WHERE period !~ '^(day|week|month)_[1-9][0-9]*$') THEN
                RAISE EXCEPTION 'Unsupported checklist period; migration cancelled';
            END IF;
        END $$;
    """)
    op.add_column("checklist_steps", sa.Column("duration_value", sa.Integer(), nullable=True))
    op.add_column("checklist_steps", sa.Column("duration_unit", sa.String(10), nullable=True))
    op.execute("""
        UPDATE checklist_steps
        SET duration_value = split_part(period, '_', 2)::integer,
            duration_unit = split_part(period, '_', 1);
    """)
    op.alter_column("checklist_steps", "duration_value", nullable=False)
    op.alter_column("checklist_steps", "duration_unit", nullable=False)
    op.create_check_constraint("ck_checklist_steps_duration_positive", "checklist_steps", "duration_value > 0")
    op.create_check_constraint("ck_checklist_steps_duration_unit", "checklist_steps", "duration_unit IN ('day', 'week', 'month')")
    op.drop_column("checklist_steps", "period")


def downgrade():
    op.add_column("checklist_steps", sa.Column("period", sa.String(30), nullable=True))
    op.execute("UPDATE checklist_steps SET period = duration_unit || '_' || duration_value::text")
    op.alter_column("checklist_steps", "period", nullable=False)
    op.drop_constraint("ck_checklist_steps_duration_unit", "checklist_steps", type_="check")
    op.drop_constraint("ck_checklist_steps_duration_positive", "checklist_steps", type_="check")
    op.drop_column("checklist_steps", "duration_unit")
    op.drop_column("checklist_steps", "duration_value")
