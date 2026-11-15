import { useCallback, useEffect, useMemo, useState } from "react";
import "./CuratorDashboard.css";

const apiBase = `http://${window.location.hostname}:${import.meta.env.VITE_API_PORT || "8000"}`;
const statusLabels = { pending: "Ожидает подтверждения от руководителя команды", approved: "Одобрена", rejected: "Отклонена", cancelled: "Отменена" };
const dateLabel = (value, options = { day: "numeric", month: "long", year: "numeric" }) => value ? new Date(`${value}T00:00:00`).toLocaleDateString("ru-RU", options) : "—";

function Avatar({ name }) {
  const initials = (name || "С").trim().split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase()).join("");
  return <div className="curator-avatar">{initials}</div>;
}

export default function CuratorDashboard({ curator }) {
  const [data, setData] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async (signal) => {
    setLoading(true); setError("");
    try {
      const url = new URL("/api/curator/dashboard", apiBase);
      url.searchParams.set("curator_id", curator.user_id);
      const response = await fetch(url, { signal });
      if (!response.ok) throw new Error("Не удалось загрузить панель куратора");
      const result = await response.json(); setData(result);
      setSelectedId((current) => result.trainees.some((item) => item.user_id === current) ? current : result.trainees[0]?.user_id ?? null);
    } catch (err) {
      if (err.name !== "AbortError") setError(err.message || "Произошла ошибка загрузки");
    } finally { if (!signal?.aborted) setLoading(false); }
  }, [curator.user_id]);

  useEffect(() => { const controller = new AbortController(); loadDashboard(controller.signal); return () => controller.abort(); }, [loadDashboard]);

  const trainees = data?.trainees || [];
  const requests = data?.time_off_requests || [];
  const selected = trainees.find((item) => item.user_id === selectedId) || null;
  const visibleTrainees = useMemo(() => trainees.filter((item) => {
    const matchesSearch = `${item.name} ${item.position} ${item.team || ""}`.toLowerCase().includes(search.toLowerCase());
    const matchesFilter = filter === "all" || (filter === "progress" ? item.progress < 100 : item.progress === 100);
    return matchesSearch && matchesFilter;
  }), [trainees, search, filter]);
  const pendingRequests = requests.filter((item) => item.status === "pending");
  const averageProgress = trainees.length ? Math.round(trainees.reduce((sum, item) => sum + item.progress, 0) / trainees.length) : 0;

  if (loading && !data) return <div className="curator-page"><div className="curator-loading">Загружаем панель куратора…</div></div>;
  if (error && !data) return <div className="curator-page"><div className="curator-empty"><h3>Не удалось открыть панель</h3><p>{error}</p><button onClick={() => loadDashboard()}>Повторить</button></div></div>;

  return <section className="curator-page">
    <div className="curator-page-heading"><div><div className="curator-eyebrow">AI-BUDDY · СОПРОВОЖДЕНИЕ</div><h2>Панель куратора</h2><p>Следи за адаптацией стажёров и помогай им двигаться вперёд</p></div><button className="curator-refresh" onClick={() => loadDashboard()} title="Обновить данные">↻ Обновить</button></div>
    <div className="curator-stats">
      <article className="curator-stat"><span>Мои стажёры</span><strong>{trainees.length}</strong><small>закреплены за тобой как за бадди</small></article>
      <article className="curator-stat"><span>Средний прогресс</span><strong>{averageProgress}%</strong><div className="curator-mini-track"><i style={{ width: `${averageProgress}%` }} /></div></article>
      <article className="curator-stat"><span>Заявки на отгул</span><strong>{pendingRequests.length}</strong><small>ожидают решения руководителя</small></article>
    </div>
    {error && <div className="curator-inline-warning">{error}</div>}
    <div className="curator-dashboard-grid">
      <section className="curator-panel curator-trainees-panel">
        <div className="curator-panel-title"><div><h3>Мои стажёры</h3><span>{trainees.length} человек</span></div></div>
        <label className="curator-search"><span>⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Поиск по имени или команде" /></label>
        <div className="curator-filters"><button className={filter === "all" ? "active" : ""} onClick={() => setFilter("all")}>Все</button><button className={filter === "progress" ? "active" : ""} onClick={() => setFilter("progress")}>В процессе</button><button className={filter === "done" ? "active" : ""} onClick={() => setFilter("done")}>Завершили</button></div>
        <div className="curator-trainee-list">
          {visibleTrainees.map((trainee) => <button key={trainee.user_id} className={`curator-trainee-row ${selectedId === trainee.user_id ? "selected" : ""}`} onClick={() => setSelectedId(trainee.user_id)}>
            <Avatar name={trainee.name} /><span className="curator-trainee-copy"><strong>{trainee.name}</strong><small>{trainee.position || "Стажёр"}</small><span className="curator-row-progress"><i style={{ width: `${trainee.progress}%` }} /></span></span><span className="curator-row-percent">{trainee.progress}%</span>
          </button>)}
          {!visibleTrainees.length && <div className="curator-list-empty">{trainees.length ? "По этому фильтру никого нет" : "Пока нет назначенных стажёров"}</div>}
        </div>
      </section>
      <section className="curator-panel curator-detail-panel">
        {selected ? <><div className="curator-profile-heading"><Avatar name={selected.name} /><div><h3>{selected.name}</h3><p>{selected.position || "Стажёр"}{selected.team ? ` · ${selected.team}` : ""}</p><div className="curator-role-tags">{selected.relationship.map((role) => <span key={role}>{role}</span>)}</div></div></div>
          <div className="curator-progress-summary"><div><span>Общий прогресс адаптации</span><strong>{selected.progress}%</strong></div><div className="curator-progress-track"><i style={{ width: `${selected.progress}%` }} /></div><small>Выполнено {selected.completed_steps} из {selected.total_steps} задач</small></div>
          <div className="curator-checklists-heading"><h4>Чек-листы</h4><span>{selected.checklists.length}</span></div>
          <div className="curator-checklist-list">{selected.checklists.map((checklist) => <article className="curator-checklist" key={checklist.id}><div className="curator-checklist-top"><strong>{checklist.title}</strong><b>{checklist.percent}%</b></div><div className="curator-progress-track small"><i style={{ width: `${checklist.percent}%` }} /></div><small>{checklist.completed} из {checklist.total} задач выполнено</small></article>)}{!selected.checklists.length && <p className="curator-muted">Стажёру пока не назначены чек-листы</p>}</div>
        </> : <div className="curator-empty-detail">Выбери стажёра, чтобы посмотреть его прогресс</div>}
      </section>
    </div>
    <section className="curator-panel curator-requests-panel">
      <div className="curator-panel-title"><div><h3>Заявки на отгулы</h3><span>Ты видишь заявки своих стажёров; решение принимает руководитель команды</span></div><span className="curator-request-count">{pendingRequests.length} новых</span></div>
      {data?.time_off_error && <div className="curator-inline-warning">{data.time_off_error}</div>}
      {requests.length ? <div className="curator-request-list">{requests.map((request) => <article className="curator-request-row" key={request.request_id}>
        <div className="curator-request-date"><strong>{dateLabel(request.date, { day: "2-digit" })}</strong><span>{dateLabel(request.date, { month: "short" })}</span></div><div className="curator-request-info"><strong>{request.employee_name}</strong><span>Отгул · {dateLabel(request.date)}</span></div><span className={`curator-status status-${request.status}`}>{statusLabels[request.status] || request.status}</span>
      </article>)}</div> : <div className="curator-no-requests"><span>✓</span><div><strong>Пока нет заявок</strong><p>Когда стажёры отправят запрос на отгул, он появится здесь. Подтвердить его может только руководитель команды</p></div></div>}
    </section>
  </section>;
}
