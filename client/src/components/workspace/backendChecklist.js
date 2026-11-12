// Временный статический чек-лист; его отметки хранятся только в интерфейсе
export const backendChecklist = {
    id: "static-backend",
    title: "Backend",
    icon: "/icons/backend.svg",
    percent: 33,
    completed: 2,
    total: 6,
    steps: [
        { id: "backend-1", title: "Подготовка окружения", status: "completed", deadline: "1 неделя" },
        { id: "backend-2", title: "Настройка Backend", status: "completed" },
        { id: "backend-3", title: "Разработка API", status: "not_started", deadline: "1 неделя" },
        { id: "backend-4", title: "Интеграция с Frontend", status: "not_started", deadline: "1 неделя" },
        { id: "backend-5", title: "Тестирование", status: "not_started", deadline: "2 неделя" },
        { id: "backend-6", title: "Подготовка к запуску", status: "not_started", deadline: "2 неделя" },
    ],
};
