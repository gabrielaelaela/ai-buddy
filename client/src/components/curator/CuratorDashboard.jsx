import { useCallback, useEffect, useMemo, useState } from "react";
import "./CuratorDashboard.css";

const apiBase = `http://${window.location.hostname}:8000`;

const statusLabels = {
  pending: "Ожидает подтверждения",
  approved: "Одобрена",
  rejected: "Отклонена",
  cancelled: "Отменена",
};

const dateLabel = (value, options = { day: "numeric", month: "long", year: "numeric" }) =>
  value ? new Date(`${value}T00:00:00`).toLocaleDateString("ru-RU", options) : "—";

function Avatar({ name }) {
  const initials = (name || "С")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");

  return <div className="curator-avatar">{initials}</div>;
}

function ProgressBar({ value }) {
  return (
    <span className="curator-progress">
      <span className="curator-progress-fill" style={{ width: `${value}%` }} />
    </span>
  );
}

export default function CuratorDashboard({ curator }) {
  const [data, setData] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(
    async (signal) => {
      setLoading(true);
      setError("");

      try {
        const url = new URL("/api/curator/dashboard", apiBase);
        url.searchParams.set("curator_id", curator.user_id);

        const response = await fetch(url, { signal });
        if (!response.ok) throw new Error("Не удалось загрузить панель куратора");

        const result = await response.json();
        setData(result);
        setSelectedId((current) =>
          result.trainees.some((item) => item.user_id === current)
            ? current
            : result.trainees[0]?.user_id ?? null
        );
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message || "Произошла ошибка загрузки");
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [curator.user_id]
  );

  useEffect(() => {
    const controller = new AbortController();
    loadDashboard(controller.signal);
    return () => controller.abort();
  }, [loadDashboard]);

  const trainees = data?.trainees || [];
  const requests = data?.time_off_requests || [];
  const selected = trainees.find((item) => item.user_id === selectedId) || null;

  const visibleTrainees = useMemo(
    () =>
      trainees.filter((item) => {
        const matchesSearch = `${item.name} ${item.position} ${item.team || ""}`
          .toLowerCase()
          .includes(search.toLowerCase());
        const matchesFilter =
          filter === "all" || (filter === "progress" ? item.progress < 100 : item.progress === 100);
        return matchesSearch && matchesFilter;
      }),
    [trainees, search, filter]
  );

  const pendingRequests = requests.filter((item) => item.status === "pending");
  const averageProgress = trainees.length
    ? Math.round(trainees.reduce((sum, item) => sum + item.progress, 0) / trainees.length)
    : 0;

  if (loading && !data) {
    return (
      <div className="curator-page">
        <div className="curator-loading">
          <h2>Загружаем панель куратора…</h2>
        </div>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="curator-page">
        <div className="curator-empty">
          <h3>Не удалось открыть панель</h3>
          <p>{error}</p>
          <button onClick={() => loadDashboard()}>Повторить</button>
        </div>
      </div>
    );
  }

  return (
    <section className="curator-page">
      <div className="curator-page-heading">
        <div>
          <h2>Панель куратора</h2>
          <p>Следи за адаптацией стажёров и помогай им двигаться вперёд</p>
        </div>

        <button className="curator-refresh" onClick={() => loadDashboard()} title="Обновить данные">
          ↻ Обновить
        </button>
      </div>

      <div className="curator-stats">
        <article className="curator-stat">
          <h3 className="curator-label">Мои стажёры</h3>
          <div className="curator-stat-row">
            <span className="curator-stat-value">{trainees.length}</span>
            <span className="curator-meta">закреплены за тобой</span>
          </div>
        </article>

        <article className="curator-stat">
          <div className="curator-stat-head">
            <h3 className="curator-label">Средний прогресс</h3>
            <span className="curator-percent">{averageProgress}%</span>
          </div>
          <ProgressBar value={averageProgress} />
        </article>

        <article className="curator-stat">
          <h3 className="curator-label">Заявки на отгул</h3>
          <div className="curator-stat-row">
            <span className="curator-stat-value">{pendingRequests.length}</span>
            <span className="curator-meta">ожидают решения руководителя</span>
          </div>
        </article>
      </div>

      {error && <div className="curator-inline-warning">{error}</div>}

      <div className="curator-dashboard-grid">
        <section className="curator-panel curator-trainees-panel">
          <div className="curator-panel-title">
            <div>
              <h3>Мои стажёры</h3>
            </div>
          </div>

          <label className="curator-search">
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Поиск по имени или команде"
            />

            <img src="icon-search.png" />
          </label>

          <div className="curator-filters">
            <button className={filter === "all" ? "active" : ""} onClick={() => setFilter("all")}>
              Все
            </button>
            <button className={filter === "progress" ? "active" : ""} onClick={() => setFilter("progress")}>
              В процессе
            </button>
            <button className={filter === "done" ? "active" : ""} onClick={() => setFilter("done")}>
              Завершили
            </button>
          </div>

          <div className="curator-trainee-list">
            {visibleTrainees.map((trainee) => (
              <button
                key={trainee.user_id}
                className={`curator-trainee-row ${selectedId === trainee.user_id ? "selected" : ""}`}
                onClick={() => setSelectedId(trainee.user_id)}
              >
                <span className="curator-trainee-top">
                  <Avatar name={trainee.name} />

                  <span className="curator-trainee-copy">
                    <span className="curator-name">{trainee.name}</span>
                    <span className="curator-meta">{trainee.position || "Стажёр"}</span>
                  </span>

                  <span className="curator-percent">{trainee.progress}%</span>
                </span>

                <ProgressBar value={trainee.progress} />
              </button>
            ))}

            {!visibleTrainees.length && (
              <div className="curator-list-empty">
                {trainees.length ? "По этому фильтру никого нет" : "Пока нет назначенных стажёров"}
              </div>
            )}
          </div>
        </section>

        <section className="curator-panel curator-detail-panel">
          {selected ? (
            <>
              <div className="curator-profile-heading">
                <Avatar name={selected.name} />

                <div>
                  <h3>{selected.name}</h3>
                  <p className="curator-meta">
                    {selected.position || "Стажёр"}
                  </p>

                </div>
              </div>

              <div className="curator-progress-summary">
                <div className="curator-summary-head">
                  <span className="curator-label">Общий прогресс адаптации</span>
                  <span className="curator-percent curator-percent-lg">{selected.progress}%</span>
                </div>

                <ProgressBar value={selected.progress} />

                <span className="curator-meta">
                  Выполнено {selected.completed_steps} из {selected.total_steps} задач
                </span>
              </div>

              <div className="curator-checklists-heading">
                <h4>Чек-листы</h4>
                <span className="curator-count">{selected.checklists.length}</span>
              </div>

              <div className="curator-checklist-list">
                {selected.checklists.map((checklist) => (
                  <article className="curator-checklist" key={checklist.id}>
                    <div className="curator-checklist-top">
                      <span className="curator-name">{checklist.title}</span>
                      <span className="curator-percent">{checklist.percent}%</span>
                    </div>

                    <ProgressBar value={checklist.percent} />

                    <span className="curator-meta">
                      {checklist.completed} из {checklist.total} задач выполнено
                    </span>
                  </article>
                ))}

                {!selected.checklists.length && (
                  <p className="curator-meta">Стажёру пока не назначены чек-листы</p>
                )}
              </div>
            </>
          ) : (
            <div className="curator-empty-detail">Выбери стажёра, чтобы посмотреть его прогресс</div>
          )}
        </section>
      </div>

      <section className="curator-panel curator-requests-panel">
        <div className="curator-panel-title">
          <div>
            <h3>Заявки на отгулы</h3>
          </div>

          <span className="curator-badge">{pendingRequests.length} новых</span>
        </div>

        {data?.time_off_error && <div className="curator-inline-warning">{data.time_off_error}</div>}

        {requests.length ? (
          <div className="curator-request-list">
            {requests.map((request) => (
              <article className="curator-request-row" key={request.request_id}>
                <div className="curator-request-date">
                  <span className="curator-date-day">{dateLabel(request.date, { day: "2-digit" })}</span>
                  <span className="curator-date-month">{dateLabel(request.date, { month: "short" })}</span>
                </div>

                <div className="curator-request-info">
                  <span className="curator-name">{request.employee_name}</span>
                  <span className="curator-meta">Отгул · {dateLabel(request.date)}</span>
                </div>

                <span className={`curator-status status-${request.status}`}>
                  {statusLabels[request.status] || request.status}
                </span>
              </article>
            ))}
          </div>
        ) : (
          <div className="curator-no-requests">
            <span className="curator-ok">✓</span>
            <div>
              <span className="curator-name">Пока нет заявок</span>
              <p className="curator-meta">
                Когда стажёры отправят запрос на отгул, он появится здесь. 
              </p>
            </div>
          </div>
        )}
      </section>
    </section>
  );
}
