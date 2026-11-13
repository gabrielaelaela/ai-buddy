import "./Workspace.css";

// API передаёт календарную дату YYYY-MM-DD, без преобразования часового пояса
function formatDeadline(value) {
    return value.split("-").reverse().join(".");
}

function Checklist({ checklist, isStepCompleted, toggleCompleted, saving }) {
    const allCompleted = checklist.steps.every(
        (step) => step.status === "completed"
    );

    // Текущим показываем первый невыполненный шаг без отдельного статуса в БД
    const activeStepIndex = checklist.steps.findIndex((step) => step.status !== "completed");

    return (
        <div className="checklist">

                <div className="checklist-header">
                    <div className="checklist-title">
                        <img src={checklist.icon} />
                        <h3>{checklist.title}</h3>
                    </div>
                </div>

                <div className="checklist-items">

                    <div className="current-step">
                        <span className="current-step-indicator">
                            <span>
                                <span></span>
                            </span>
                        </span>

                        <span className="step-title">
                            {allCompleted ? (
                                <div>Все шаги выполнены</div>
                            ) : (
                                <div>
                                    Текущий шаг: {activeStepIndex !== -1 && checklist.steps[activeStepIndex] && (
                                        <>
                                            {activeStepIndex + 1}. {checklist.steps[activeStepIndex].title}
                                        </>
                                    )}
                                </div>
                            )}
                        </span>

                        {!allCompleted && checklist.steps[activeStepIndex].deadline && (
                            <span className="step-deadline current-step-deadline">
                                До {formatDeadline(checklist.steps[activeStepIndex].deadline)}
                            </span>
                        )}
                        
                    </div>


                    {checklist.steps.map((step, index) => {
                        return (
                            <div
                                className="checklist-step"
                                key={step.id}
                            >
                                <div className="checklist-step-header">
                                    <div className="checklist-step-info">
                                        <span
                                            className={`step-indicator ${
                                                isStepCompleted(index)
                                                    ? "step-completed"
                                                    : "step-upcoming"
                                            }`}
                                            role="checkbox"
                                            tabIndex={saving ? -1 : 0}
                                            aria-checked={isStepCompleted(index)}
                                            aria-label={step.title}
                                            aria-disabled={saving}
                                            onClick={() => !saving && toggleCompleted(index)}
                                            onKeyDown={(event) => {
                                                if (event.key === " " || event.key === "Enter") {
                                                    event.preventDefault();
                                                    if (!saving) toggleCompleted(index);
                                                }
                                            }}
                                        >
                                            {isStepCompleted(index) && (
                                                <span className="step-check">✓</span>
                                            )}
                                        </span>

                                        <span className="step-title">
                                            {step.title}
                                        </span>
                                    </div>

                                    <div className="checklist-step-right">
                                        {step.deadline && (
                                            <span className="step-deadline">
                                                До {formatDeadline(step.deadline)}
                                            </span>
                                        )}
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>
    )
}

export default Checklist;
