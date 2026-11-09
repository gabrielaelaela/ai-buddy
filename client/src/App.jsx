
import { useState } from "react";
import "./App.css";

import Sidebar from "./components/sidebar/Sidebar";
import Chat from "./components/chat/Chat";
import Workspace from "./components/workspace/Workspace";
import { sendMessage } from "./services/chat";

function App() {
  const [messages, setMessages] = useState([]);
  const [isWaiting, setWaiting] = useState(false);

  async function sendHandler(message) {
    const text = message.trim();

    if (!text || isWaiting) return;

    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        text,
        role: "user",
      },
    ]);

    setWaiting(true);

    try {
      const reply = await sendMessage(text);

      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          text: reply,
          role: "assistant",
        },
      ]);
    } catch (error) {
      console.error("Ошибка отправки сообщения:", error);

      setMessages((prev) => [
        ...prev,
        {
          text: "Не удалось получить ответ от сервера. Попробуйте ещё раз.",
          role: "assistant",
        },
      ]);
    } finally {
      setWaiting(false);
    }
  }

  return (
    <div className="app">
      <Sidebar />

      <main className="app-main">
        <Chat
          messages={messages}
          onSend={sendHandler}
          isWaiting={isWaiting}
        />
        <Workspace />
      </main>
    </div>
  );
}

export default App;
