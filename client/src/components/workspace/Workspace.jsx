import { useEffect, useRef, useState } from "react";
import "./Workspace.css";
import CardHeader from "./CardHeader";
import Checklist from "./Checklist";
import { getChecklists, setStepCompleted } from "../../services/checklists";

function Workspace() {
    const [selected, setSelected] = useState(null);
    const [checklists, setChecklists] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);
    const savingRef = useRef(false);

    useEffect(() => {
        const controller = new AbortController();
        // Загружаем назначенные пользователю чек-листы из PostgreSQL
        getChecklists(controller.signal)
            .then((items) => {
                setChecklists(items);
                setSelected(items[0]?.id ?? null);
                setLoading(false);
            })
            .catch((err) => {
                if (err.name === "AbortError") {
                    console.log("Запрос чек-листов отменён");
                    return;
                }

                console.error("Ошибка загрузки чек-листов:", err);
                setError(err.message);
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
        const step = checklist.steps[index];
        try {
            const completedNext = step.status !== "completed";
            await setStepCompleted(step.id, completedNext);
            // Для обоих чек-листов процент и отметки получаем из БД через сервер
            setChecklists(await getChecklists());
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
