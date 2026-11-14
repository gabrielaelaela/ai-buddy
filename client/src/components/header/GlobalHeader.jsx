
import "./GlobalHeader.css";

function getInitials(fullName) {
  return fullName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function Header({ employee, onLogout }) {
  const avatarClass =
    employee?.role === "Куратор" ? "curator" : "intern";

  return (
    <header className="header">
      <div className="header-title">
        <h1>
          <img src="/avito.svg" alt="" />
          Авито Start <span>|</span> AI-buddy
        </h1>
      </div>

      <div className="header-profile">
        <div className={`profile-avatar ${avatarClass}`}>
          {employee?.name?.trim() ? getInitials(employee.name) : "…"}
        </div>

        <div className="profile-info">
          <span className="profile-name">
            {employee?.name ?? "Загрузка профиля…"}
          </span>

          <span className="profile-role">
            {employee?.role ?? ""}
          </span>
        </div>

        <button
          className="logout-button"
          type="button"
          onClick={onLogout}
          title="Выйти"
          aria-label="Выйти"
        >
          <img src="/logout.png" alt="" />
        </button>
      </div>
    </header>
  );
}

export default Header;
