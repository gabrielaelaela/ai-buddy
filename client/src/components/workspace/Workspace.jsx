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
                if (err.name === "AbortError") return;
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
            // Показываем новую отметку только после успешного сохранения в БД
            const completedNext = step.status !== "completed";
            // Статический Backend пока меняем локально, остальные шаги сохраняем в БД
            const updated = checklistId === backendChecklist.id
                ? { status: completedNext ? "completed" : "not_started" }
                : await setStepCompleted(step.id, completedNext);
            setChecklists((items) => items.map((item) => {
                if (item.id !== checklistId) return item;
                const steps = item.steps.map((entry) => entry.id === step.id
                    ? { ...entry, status: updated.status } : entry);
                const completed = steps.filter((entry) => entry.status === "completed").length;
                return { ...item, steps, completed, percent: Math.round(completed / steps.length * 100) };
            }));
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
