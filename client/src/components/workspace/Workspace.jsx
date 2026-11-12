import { useEffect, useRef, useState } from "react";
import "./Workspace.css";
import CardHeader from "./CardHeader";
import Checklist from "./Checklist";
import { backendChecklist } from "./backendChecklist";
import { getChecklists, setStepCompleted } from "../../services/checklists";

function Workspace() {
    const [selected, setSelected] = useState(null);
    const [checklists, setChecklists] = useState([backendChecklist]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);
    const savingRef = useRef(false);

    useEffect(() => {
        const controller = new AbortController();
        // Загружаем назначенные пользователю чек-листы из PostgreSQL
        getChecklists(controller.signal)
            .then((items) => {
                setChecklists([...items, backendChecklist]);
                setSelected(items[0]?.id ?? backendChecklist.id);
                setLoading(false);
            })
            .catch((err) => {
                if (err.name === "AbortError") {
                    console.log("Запрос чек-листов отменён");
                    return;
                }

                console.error("Ошибка загрузки чек-листов:", err);
                setError(err.message);
                setSelected(backendChecklist.id);
                setLoading(false);
            });
        return () => controller.abort();
    }, []);

    const checklist = checklists.find((item) => item.id === selected);
    const isStepCompleted = (index) => checklist.steps[index].status === "completed";

    async function toggleCompleted(index) {
        if (savingRef.current) return;
        savingRef.current = true;
        setSaving(true);
        setError("");
        const checklistId = checklist.id;
        const step = checklist.steps[index];
        try {
            const completedNext = step.status !== "completed";
            if (checklistId === backendChecklist.id) {
                // Меняем локальную галочку Backend, сохраняя статический процент
                setChecklists((items) => items.map((item) => item.id !== checklistId ? item : {
                    ...item,
                    steps: item.steps.map((entry) => entry.id === step.id
                        ? { ...entry, status: completedNext ? "completed" : "not_started" } : entry),
                }));
            } else {
                await setStepCompleted(step.id, completedNext);
                // Процент и отметки получаем с сервера после сохранения
                const updated = await getChecklists();
                setChecklists((items) => [
                    ...updated,
                    ...items.filter((item) => item.id === backendChecklist.id),
                ]);
            }
        } catch (err) {
            setError(err.message);
        } finally {
            savingRef.current = false;
            setSaving(false);
        }
    }

    return (
        <div className="workspace">
            <h3>Мои чек-листы</h3>
            {loading && <p role="status">Загрузка чек-листов…</p>}
            {error && <p role="alert">{error}</p>}
            {!loading && !error && checklists.length === 0 && <p>Чек-листы пока не назначены</p>}
            <div className="workspace-menu">
                {checklists.map((item) => (
                    <CardHeader key={item.id} nameid={item.id} checklist={item}
                        onClick={setSelected} selected={selected} />
                ))}
            </div>
            {checklist && <Checklist checklist={checklist} isStepCompleted={isStepCompleted}
                toggleCompleted={toggleCompleted} saving={saving} />}
        </div>
    );
}

export default Workspace;
