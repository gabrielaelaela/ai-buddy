
import { useEffect, useState } from "react";
import "./Authorization.css";

function getInitials(fullName) {
  return fullName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function Authorization({ onSelectUser }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function fetchUsers() {
      try {
        const response = await fetch(
          `http://${window.location.hostname}:${import.meta.env.VITE_API_PORT || "8000"}/api/users`
        );

        if (!response.ok) {
          throw new Error("Не удалось загрузить пользователей");
        }

        const data = await response.json();
        setUsers(data);
      } catch (error) {
        console.error(error);
        setError("Не удалось загрузить список пользователей");
      } finally {
        setLoading(false);
      }
    }

    fetchUsers();
  }, []);

  return (
    <div className="authorization">
      <div className="authorization-card">
        <h1>Добро пожаловать!</h1>

        <p className="authorization-subtitle">
          Выберите пользователя для входа в AI-buddy
        </p>

        <div className="authorization-users">
          <h2>Выберите пользователя</h2>

          {loading && (
            <p className="authorization-message">
              Загружаем пользователей...
            </p>
          )}

          {error && (
            <p className="authorization-error">{error}</p>
          )}

          {!loading && !error && users.length === 0 && (
            <p className="authorization-message">
              Пользователи не найдены
            </p>
          )}

          {!loading && !error && users.map((user) => (
            <button
              key={user.user_id}
              className="authorization-user"
              onClick={() => onSelectUser(user)}
            >
              <div className={`authorization-avatar ${
                user.role.includes("Куратор") ? "curator" : "intern"
              }`}>
                {getInitials(user.name)}
              </div>

              <div className="authorization-user-info">
                <span className="authorization-user-name">
                  {user.name}
                </span>

                <span className="authorization-user-role">
                  {user.role}
                </span>
              </div>

              <span className="authorization-arrow">›</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

export default Authorization;
