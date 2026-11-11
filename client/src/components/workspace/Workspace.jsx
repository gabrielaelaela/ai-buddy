
import { useState } from "react";
import "./Workspace.css";

const checklists = {
    organizational: {
        title: "Организационный",
        icon: "📅",
        percent: 43,
        completed: 3,
        total: 7,
        steps: [
            {
                title: "Организационные моменты",
                status: "completed",
                deadline: "1 неделя",
                tasks: [
                    "Сформулировать основные цели",
                    "Определить ожидаемый результат",
                    "Согласовать цели",
                ],
            },
            {
                title: "Запроси у куратора методичку",
                status: "completed",
                deadline: "1 неделя",
                tasks: [
                    "Составить план работ",
                    "Определить этапы",
                ],
            },
            {
                title: "Познакомься с командой",
                status: "completed",
                deadline: "1 неделя",
                tasks: [
                    "Определить ответственных",
                    "Распределить задачи",
                ],
            },
            {
                title: "Работа с наставником",
                status: "current",
                deadline: "1 неделя",
                tasks: [
                    "Попроси добавить себя во все ключевые каналы и чаты",
                    "Обсуди с наставником встречи и задай вопросы",
                    "Заведи конспект встреч, фиксируй информацию и обратную связь",
                ],
            },
            {
                title: "Запроси доступ в пространство команды",
                status: "upcoming",
                deadline: "1 неделя",
                tasks: [
                    "Составить график",
                    "Согласовать дедлайны",
                ],
            },
            {
                title: "Запроси инструмент для отслеживания прогресса",
                status: "upcoming",
                deadline: "2 неделя",
                tasks: [
                    "Проверить выполнение задач",
                    "Подготовить итоговый отчёт",
                ],
            },
            {
                title: "Изучи документы и мануалы команды",
                status: "upcoming",
                deadline: "2 неделя",
                tasks: [
                    "Подвести итоги",
                    "Зафиксировать результаты",
                ],
            },
        ],
    },

    technical: {
        title: "Технический",
        icon: "</>",
        percent: 33,
        completed: 2,
        total: 6,
        steps: [
            {
                title: "Подготовка окружения",
                status: "completed",
                deadline: "1 неделя",
                tasks: [
                    "Установить необходимые инструменты",
                    "Настроить окружение",
                ],
            },
            {
                title: "Настройка Backend",
                status: "completed",
                deadline: "1 неделя",
                tasks: [
                    "Создать структуру проекта",
                    "Настроить сервер",
                ],
            },
            {
                title: "Разработка API",
                status: "current",
                deadline: "1 неделя",
                tasks: [
                    "Создать необходимые endpoints",
                    "Настроить обработку запросов",
                    "Добавить валидацию данных",
                ],
            },
            {
                title: "Интеграция с Frontend",
                status: "upcoming",
                deadline: "1 неделя",
                tasks: [
                    "Подключить API",
                    "Проверить обмен данными",
                ],
            },
            {
                title: "Тестирование",
                status: "upcoming",
                deadline: "1 неделя",
                tasks: [
                    "Проверить основные сценарии",
                    "Исправить найденные ошибки",
                ],
            },
            {
                title: "Подготовка к запуску",
                status: "upcoming",
                deadline: "1 неделя",
                tasks: [
                    "Проверить конфигурацию",
                    "Подготовить релиз",
                ],
            },
        ],
    },
};

function Workspace() {
    const [selected, setSelected] = useState("organizational");

    const [expandedSteps, setExpandedSteps] = useState({
        organizational: [3],
        technical: [2],
    });

    const checklist = checklists[selected];

    function toggleStep(index) {
        setExpandedSteps((prev) => {
            const current = prev[selected] || [];

            return {
                ...prev,
                [selected]: current.includes(index)
                    ? current.filter((item) => item !== index)
                    : [...current, index],
            };
        });
    }

    return (
        <div className="workspace">
            <h3>Мои чек-листы</h3>

            <div className="workspace-menu">

                {/* Организационный чек-лист */}
                <div
                    className={`workspace-card ${selected === "organizational" ? "workspace-card-active" : ""}`}
                    onClick={() => setSelected("organizational")}
                >
                    <div className="workspace-card-header">
                        <div className="workspace-card-title">
                            <span>📅</span>
                            <p>Организационный</p>
                        </div>

                        <span className="workspace-percent">43%</span>
                    </div>

                    <div className="progress-bar">
                        <div
                            className="progress-fill"
                            style={{ width: "43%" }}
                        ></div>
                    </div>

                    <p className="workspace-steps">
                        3 из 7 шагов выполнено
                    </p>
                </div>

                {/* Технический чек-лист */}
                <div
                    className={`workspace-card ${selected === "technical" ? "workspace-card-active" : ""}`}
                    onClick={() => setSelected("technical")}
                >
                    <div className="workspace-card-header">
                        <div className="workspace-card-title">
                            <span>&lt;/&gt;</span>
                            <p>Технический</p>
                        </div>

                        <span className="workspace-percent">33%</span>
                    </div>

                    <div className="progress-bar">
                        <div
                            className="progress-fill progress-fill-blue"
                            style={{ width: "33%" }}
                        ></div>
                    </div>

                    <div className="workspace-card-footer">
                        <p className="workspace-steps">
                            2 из 6 шагов выполнено
                        </p>

                        <span className="workspace-label">
                            Backend
                        </span>
                    </div>
                </div>

            </div>

            {/* Список шагов выбранного чек-листа */}
            <div className="checklist">

                <div className="checklist-header">
                    <div className="checklist-title">
                        <span>{checklist.icon}</span>
                        <h3>{checklist.title}</h3>
                    </div>
                </div>

                <div className="checklist-items">
                    {checklist.steps.map((step, index) => {
                        const isExpanded =
                            expandedSteps[selected]?.includes(index);

                        return (
                            <div
                                className="checklist-step"
                                key={index}
                            >
                                <div
                                    className={`checklist-step-header ${step.status === "current" ? "checklist-step-current" : ""}`}
                                    onClick={() => toggleStep(index)}
                                >
                                    <div className="checklist-step-info">

                                        <span
                                            className={`step-indicator step-${step.status}`}
                                        >
                                            {step.status === "completed" && (
                                                <span className="step-check">✓</span>
                                            )}

                                            {step.status === "current" && index + 1}
                                        </span>

                                        <span className="step-title">
                                            {step.status === "current"
                                                ? `Текущий шаг: ${index + 1}, ${step.title}`
                                                : step.title}
                                        </span>
                                    </div>

                                    <div className="checklist-step-right">
                                        <span className="step-deadline">
                                            {step.deadline}
                                        </span>

                                        <span className={`step-arrow ${isExpanded ? "step-arrow-open" : ""}`}>
                                            ›
                                        </span>
                                    </div>
                                </div>

                                {isExpanded && (
                                    <div className="checklist-step-tasks">
                                        {step.tasks.map((task, taskIndex) => (
                                            <label
                                                className="checklist-task"
                                                key={taskIndex}
                                            >
                                                <input
                                                    type="checkbox"
                                                    defaultChecked={step.status === "completed"}
                                                />

                                                <span>{task}</span>
                                            </label>
                                        ))}
                                    </div>
                                )}
                            </div>
                        );
                    })}
                </div>
            </div>
        </div>
    );
}

export default Workspace;
