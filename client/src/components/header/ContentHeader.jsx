import "./ContentHeader.css";

function ContentHeader({ employee }) {
  // Для приветствия используем первое слово имени из профиля
  const firstName = employee?.name.trim().split(/\s+/)[0];
  return (
    <header className="content-header">
      <h2>{firstName ? `Привет, ${firstName}!👋` : "Привет!👋"}</h2>
      <p>Твой путь адаптации в команде Платформы</p>
    </header>
  );
}

export default ContentHeader;
