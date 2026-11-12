
import "./GlobalHeader.css";

function getInitials(fullName) {
  return fullName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function Header() {
  const employee = {
    name: "Анна К.",
    role: "Стажёр",
  };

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
          {getInitials(employee.name)}
        </div>

        <div className="profile-info">
          <span className="profile-name">
            {employee.name}
          </span>
          <span className="profile-role">
            {employee.role}
          </span>
        </div>
      </div>
    </header>
  );
}

export default Header;
