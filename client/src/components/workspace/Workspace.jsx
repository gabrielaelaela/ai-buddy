
import { useEffect, useRef, useState } from "react";
import "./Workspace.css";
import CardHeader from "./CardHeader";
import Checklist from "./Checklist";
import { getChecklists, setStepCompleted } from "../../services/checklists";

function Workspace({ userId }) {
    const [selected, setSelected] = useState(null);
    const [checklists, setChecklists] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [saving, setSaving] = useState(false);
    const savingRef = useRef(false);

    useEffect(() => {
        if (!userId) return;

        const controller = new AbortController();

        setLoading(true);
        setError("");
        setChecklists([]);
        setSelected(null);

        getChecklists(userId, controller.signal)
            .then((items) => {
                setChecklists(items);
                setSelected(items[0]?.id ?? null);
                setLoading(false);
            })
            .catch((err) => {
                if (err.name === "AbortError") return;

                console.error("Ошибка загрузки чек-листов:", err);
                setError(err.message);
                setLoading(false);
            });

        return () => controller.abort();
    }, [userId]);

    const checklist = checklists.find((item) => item.id === selected);

    const isStepCompleted = (index) =>
        checklist?.steps[index]?.status === "completed";

    async function toggleCompleted(index) {
        if (savingRef.current || !checklist || !userId) return;

        savingRef.current = true;
        setSaving(true);
        setError("");

        const step = checklist.steps[index];

        try {
            const completedNext = step.status !== "completed";

            await setStepCompleted(userId, step.id, completedNext);

            // Повторно загружаем актуальное состояние из БД
            const items = await getChecklists(userId);
            setChecklists(items);
        } catch (err) {
            console.error("Ошибка обновления шага:", err);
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

            {!loading && !error && checklists.length === 0 && (
                <p>Чек-листы пока не назначены</p>
            )}

            <div className="workspace-menu">
                {checklists.map((item) => (
                    <CardHeader
                        key={item.id}
                        nameid={item.id}
                        checklist={item}
                        onClick={setSelected}
                        selected={selected}
                    />
                ))}
            </div>

            {checklist && (
                <Checklist
                    checklist={checklist}
                    isStepCompleted={isStepCompleted}
                    toggleCompleted={toggleCompleted}
                    saving={saving}
                />
            )}
        </div>
    );
}

export default Workspace;
