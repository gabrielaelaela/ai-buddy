
"""Seed initial organizational checklist."""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    # Создаём демонстрационного пользователя, если его ещё нет.
    op.execute("""
        INSERT INTO users (
            user_id, name, team, position, department
        )
        VALUES (
            1, 'Анна Смирнова', 'AI Buddy',
            'Backend-разработчик', 'Разработка'
        )
        ON CONFLICT (user_id) DO NOTHING;

        -- Синхронизируем последовательность ID пользователей.
        SELECT setval(
            pg_get_serial_sequence('users', 'user_id'),
            GREATEST((SELECT MAX(user_id) FROM users), 1),
            true
        );
    """)

    # Создаём организационный чек-лист.
    op.execute("""
        INSERT INTO checklists (type, name, icon_path)
        VALUES (
            'organizational',
            'Организационный',
            '/icons/calendar.svg'
        )
        ON CONFLICT (type) DO UPDATE
        SET
            name = EXCLUDED.name,
            icon_path = EXCLUDED.icon_path;
    """)

    # Добавляем шесть шагов.
    op.execute("""
        INSERT INTO checklist_steps (
            checklist_id, name, step_number, description, period
        )
        SELECT
            c.checklist_id,
            s.name,
            s.step_number,
            s.description,
            s.period
        FROM checklists c
        CROSS JOIN (VALUES
            (1, 'Попроси куратора добавить тебя в необходимые чаты и каналы',
             'Попроси куратора добавить тебя в Telegram-чат команды и общий чат компании, а также в необходимые закрытые чаты и каналы.',
             'week_1'),
            (2, 'Запроси доступ к Confluence',
             'Для оформления доступа заполни заявку с помощью AI-buddy.',
             'week_1'),
            (3, 'Запроси доступ к Jira',
             'Для оформления доступа заполни заявку с помощью AI-buddy.',
             'week_1'),
            (4, 'Договорись с куратором о регулярных индивидуальных встречах',
             'На встречах куратор расскажет об особенностях работы в команде, инструментах и задачах. Согласуйте удобное расписание встреч.',
             'week_1'),
            (5, 'Заведи конспект встреч с куратором',
             'Записывай информацию со встреч с куратором: сведения о компании, договорённости и обратную связь по твоей работе.',
             'week_1'),
            (6, 'Изучи документы и инструкции по работе в команде',
             'Изучи документы и инструкции, которыми с тобой поделился бадди. Если материалов не хватает, попроси его прислать необходимые ссылки.',
             'week_2')
        ) AS s(step_number, name, description, period)
        WHERE c.type = 'organizational'
        ON CONFLICT (checklist_id, step_number) DO UPDATE
        SET
            name = EXCLUDED.name,
            description = EXCLUDED.description,
            period = EXCLUDED.period;
    """)

    # Назначаем чек-лист пользователю.
    op.execute("""
        INSERT INTO user_checklists (user_id, checklist_id)
        SELECT 1, checklist_id
        FROM checklists
        WHERE type = 'organizational'
        ON CONFLICT (user_id, checklist_id) DO NOTHING;
    """)


def downgrade():
    # Удаляем прогресс шагов организационного чек-листа.
    op.execute("""
        DELETE FROM user_step_progress
        WHERE step_id IN (
            SELECT s.step_id
            FROM checklist_steps s
            JOIN checklists c
                ON c.checklist_id = s.checklist_id
            WHERE c.type = 'organizational'
        );
    """)

    # Удаляем назначение чек-листа.
    op.execute("""
        DELETE FROM user_checklists
        WHERE checklist_id IN (
            SELECT checklist_id
            FROM checklists
            WHERE type = 'organizational'
        );
    """)

    # Удаляем чек-лист вместе с его шагами.
    op.execute("""
        DELETE FROM checklists
        WHERE type = 'organizational';
    """)
