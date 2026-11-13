-- Создаём Backend-чек-лист и назначаем Анне одной транзакцией.
BEGIN;

INSERT INTO checklists (type, name, icon_path)
VALUES ('backend', 'Backend', '/icons/backend.svg')
ON CONFLICT (type) DO UPDATE
SET name = EXCLUDED.name, icon_path = EXCLUDED.icon_path;

-- Повторный запуск обновляет содержимое шагов, сохраняя их ID и прогресс.
INSERT INTO checklist_steps (checklist_id, name, step_number, description, period)
SELECT c.checklist_id, s.name, s.step_number, s.description, s.period
FROM checklists c
CROSS JOIN (VALUES
    (1, 'Изучи Agile-методологию',
     'AI-buddy поможет тебе разобраться, что такое Agile и зачем он нужен.', 'week_1'),
    (2, 'Изучи принципы разработки Авито',
     'Принципы разработки можно найти в AvitoTech Playbook: https://github.com/avito-tech/playbook/blob/master/development-principles.md', 'week_1'),
    (3, 'Установи инструменты для работы с запросами и Kubernetes',
     'Установи Bruno для отправки запросов или Charles для анализа HTTP-трафика, а также Lens для работы с Kubernetes.', 'week_2'),
    (4, 'Изучи Zero Bug Policy',
     'В технологическом блоге AvitoTech на Хабре можно найти статьи на эту тему. Начни с этой: https://habr.com/p/480736/', 'month_1'),
    (5, 'Изучи паттерн проектирования «Наблюдатель»',
     'В технологическом блоге AvitoTech на Хабре можно найти статьи на эту тему. Начни с этой: https://habr.com/p/857330/', 'month_1')
) AS s(step_number, name, description, period)
WHERE c.type = 'backend'
ON CONFLICT (checklist_id, step_number) DO UPDATE
SET name = EXCLUDED.name, description = EXCLUDED.description, period = EXCLUDED.period;

INSERT INTO user_checklists (user_id, checklist_id)
SELECT 1, checklist_id FROM checklists WHERE type = 'backend'
ON CONFLICT (user_id, checklist_id) DO NOTHING;

COMMIT;
