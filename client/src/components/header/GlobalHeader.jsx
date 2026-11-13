
import "./GlobalHeader.css";

function getInitials(fullName) {
  return fullName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function Header({ employee }) {

  console.log(employee);

  return (
    <header className="header">
      <div className="header-title">
        <h1>
          <img src="avito.svg" alt="" />
            Авито Start <span>|</span> AI-buddy
        </h1>
      </div>

      <div className="header-profile">
        <div className="profile-avatar">
          {employee ? getInitials(employee.name) : "…"}
        </div>

        <div className="profile-info">
          <span className="profile-name">
            {employee?.name ?? "Загрузка профиля…"}
          </span>
          <span className="profile-role">
            {employee?.position ?? ""}
          </span>
        </div>
      </div>
    </header>
  );
}

export default Header;
