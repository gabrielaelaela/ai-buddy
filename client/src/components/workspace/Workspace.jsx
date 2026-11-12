
import { useState } from "react";
import "./Workspace.css";
import CardHeader from "./CardHeader";
import Checklist from "./Checklist";

const initialChecklists = {
    organizational: {
        title: "Организационный",
        icon: "./icons/calendar.svg",
        percent: 43,
        completed: 3,
        total: 7,
        steps: [
            {
                title: "Организационные моменты",
                status: "completed",
                deadline: "1 неделя",
            },
            {
                title: "Запроси у куратора методичку",
                status: "completed",
                deadline: "1 неделя",
            },
            {
                title: "Познакомься с командой",
                status: "completed",
                deadline: "1 неделя",
            },
            {
                title: "Работа с наставником",
                status: "current",
                deadline: "1 неделя",
            },
            {
                title: "Запроси доступ в пространство команды",
                status: "upcoming",
                deadline: "1 неделя",
            },
            {
                title: "Запроси инструмент для отслеживания прогресса",
                status: "upcoming",
                deadline: "2 неделя",
            },
            {
                title: "Изучи документы и мануалы команды",
                status: "upcoming",
                deadline: "2 неделя",
            },
        ],
    },

    technical: {
        title: "Backend",
        icon: "./icons/backend.svg",
        percent: 33,
        completed: 2,
        total: 6,
        steps: [
            {
                title: "Подготовка окружения",
                status: "completed",
                deadline: "1 неделя",
            },
            {
                title: "Настройка Backend",
                status: "completed",
                deadline: "1 неделя",
            },
            {
                title: "Разработка API",
                status: "current",
                deadline: "1 неделя",
            },
            {
                title: "Интеграция с Frontend",
                status: "upcoming",
                deadline: "1 неделя",
            },
            {
                title: "Тестирование",
                status: "upcoming",
                deadline: "1 неделя",
            },
            {
                title: "Подготовка к запуску",
                status: "upcoming",
                deadline: "1 неделя",
            },
        ],
    },
};

function Workspace() {
    const [selected, setSelected] = useState("organizational");
    const [checklists, setChecklists] = useState(initialChecklists);

    const checklist = checklists[selected];

    const isStepCompleted = (index) => {
        return checklists[selected].steps[index].status === "completed";
    };

    const toggleCompleted = (index) => {
        setChecklists((prev) => {
            const currentChecklist = prev[selected];
            const updatedSteps = currentChecklist.steps.map((step) => ({
                ...step,
            }));

            const isCompleted = updatedSteps[index].status === "completed";

            if (isCompleted) {
                // Снимаем флаг: этот шаг становится текущим
                updatedSteps.forEach((step) => {
                    if (step.status === "current") {
                        step.status = "upcoming";
                    }
                });

                updatedSteps[index].status = "current";

            } else {
                // Ставим флаг: шаг становится выполненным
                const wasCurrent = updatedSteps[index].status === "current";

                updatedSteps[index].status = "completed";

                // Если завершили текущий шаг, назначаем следующий
                if (wasCurrent) {
                    const nextIndex = updatedSteps.findIndex(
                        (step) => step.status === "upcoming"
                    );

                    if (nextIndex !== -1) {
                        updatedSteps[nextIndex].status = "current";
                    }
                }
            }

            return {
                ...prev,
                [selected]: {
                    ...currentChecklist,
                    steps: updatedSteps,
                },
            };
        });
    };
    return (
        <div className="workspace">
            <h3>Мои чек-листы</h3>

            <div className="workspace-menu">

                {Object.entries(checklists).map(([key, checklist]) => (
                    <CardHeader
                        key={key}
                        nameid={key}
                        checklist={checklist}
                        onClick={setSelected}
                        selected={selected}
                    />
                ))}
                
            </div>

            {/* Список шагов выбранного чек-листа */}
            <Checklist checklist={checklist} isStepCompleted={isStepCompleted} toggleCompleted={toggleCompleted} />
        </div>
    );
}

export default Workspace;
