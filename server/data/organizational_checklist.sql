-- Создаём чек-лист, шаги и назначение Анне одной транзакцией.
BEGIN;

INSERT INTO checklists (type, name, icon_path)
VALUES ('organizational', 'Организационный', '/icons/calendar.svg')
ON CONFLICT (type) DO UPDATE
SET name = EXCLUDED.name, icon_path = EXCLUDED.icon_path;

-- При повторном выполнении обновляем шаги по номеру без дубликатов.
INSERT INTO checklist_steps (checklist_id, name, step_number, description, period)
SELECT c.checklist_id, s.name, s.step_number, s.description, s.period
FROM checklists c
CROSS JOIN (VALUES
    (1, 'Попроси куратора добавить тебя в необходимые чаты и каналы',
     'Попроси куратора добавить тебя в Telegram-чат команды и общий чат компании, а также в необходимые закрытые чаты и каналы.', 'week_1'),
    (2, 'Запроси доступ к Confluence',
     'Для оформления доступа заполни заявку с помощью AI-buddy.', 'week_1'),
    (3, 'Запроси доступ к Jira',
     'Для оформления доступа заполни заявку с помощью AI-buddy.', 'week_1'),
    (4, 'Договорись с куратором о регулярных индивидуальных встречах',
     'На встречах куратор расскажет об особенностях работы в команде, инструментах и задачах. Согласуйте удобное расписание встреч.', 'week_1'),
    (5, 'Заведи конспект встреч с куратором',
     'Записывай информацию со встреч с куратором: сведения о компании, договорённости и обратную связь по твоей работе.', 'week_1'),
    (6, 'Изучи документы и инструкции по работе в команде',
     'Изучи документы и инструкции, которыми с тобой поделился бадди. Если материалов не хватает, попроси его прислать необходимые ссылки.', 'week_2')
) AS s(step_number, name, description, period)
WHERE c.type = 'organizational'
ON CONFLICT (checklist_id, step_number) DO UPDATE
SET name = EXCLUDED.name, description = EXCLUDED.description, period = EXCLUDED.period;

-- Существующее назначение и время его создания сохраняем.
INSERT INTO user_checklists (user_id, checklist_id)
SELECT 1, checklist_id FROM checklists WHERE type = 'organizational'
ON CONFLICT (user_id, checklist_id) DO NOTHING;

COMMIT;
