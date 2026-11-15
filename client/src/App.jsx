
import { useState, useEffect, useRef } from "react";
import "./App.css";

import Authorization from "./components/authorization/Authorization";
import Header from "./components/header/GlobalHeader";
import ContentHeader from "./components/header/ContentHeader";
import Chat from "./components/chat/Chat";
import Workspace from "./components/workspace/Workspace";
import CuratorDashboard from "./components/curator/CuratorDashboard";
import { WebSocketClient } from "./services/websocket";

function App() {
  const [messages, setMessages] = useState([]);
  const [employee, setEmployee] = useState(null);
  const [selectedUserId, setSelectedUserId] = useState(null);
  const [activeView, setActiveView] = useState("chat");

  const [isWaiting, setWaiting] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState("disconnected");

  const socketRef = useRef(null);

  // Подключаем WebSocket после выбора пользователя
  useEffect(() => {
    if (!selectedUserId) return;

    const client = new WebSocketClient();
    socketRef.current = client;

    client.connect({
      userId: selectedUserId,

      onMessage: (data) => {
        if (data.type === "history") {
          setEmployee(data.user);
          setMessages(data.messages);
          setConnectionStatus("connected");
          return;
        }

        if (data.type === "message") {
          setMessages((prev) => [
            ...prev,
            {
              id: crypto.randomUUID(),
              text: data.text,
              sources: data.sources || [],
              role: "assistant",
              createdAt: new Date().toISOString(),
            },
          ]);

          setWaiting(false);
        }

        if (data.type === "error") {
          console.error(data.error);
          setWaiting(false);
        }
      },

      onStatusChange: (status) => {
        console.log("Connection status:", status);

        // После открытия сокета ждём историю
        setConnectionStatus(
          status === "connected" ? "connecting" : status
        );
      },
    });

    return () => {
      client.close();
      socketRef.current = null;
    };
  }, [selectedUserId]);

  // Отправка сообщения
  function sendHandler(message) {
    const text = message.trim();

    if (!text || isWaiting || connectionStatus !== "connected") {
      return;
    }

    const sent = socketRef.current?.send(text);

    if (!sent) {
      console.error("Нет подключения к серверу");
      return;
    }

    setMessages((prev) => [
      ...prev,
      {
        id: crypto.randomUUID(),
        text,
        role: "user",
        createdAt: new Date().toISOString(),
      },
    ]);

    setWaiting(true);
  }

  // Выбор пользователя на экране авторизации
  function handleSelectUser(user) {
    setMessages([]);
    setEmployee(user);
    setWaiting(false);
    setConnectionStatus("connecting");
    setSelectedUserId(user.user_id);
    setActiveView("chat");
  }

  function handleLogout() {
    socketRef.current?.close();
    socketRef.current = null;

    setSelectedUserId(null);
    setEmployee(null);
    setMessages([]);
    setWaiting(false);
    setConnectionStatus("disconnected");
    setActiveView("chat");
  }

  return (
    <div className="app">
      {!selectedUserId ? (
        <Authorization onSelectUser={handleSelectUser} />
      ) : (
        <>
          <Header employee={employee} onLogout={handleLogout} />

          <main className={`app-main ${activeView === "curator" ? "app-main-curator" : ""}`}>
            {employee?.role?.includes("Куратор") && (
              <nav className="app-view-tabs" aria-label="Разделы AI Buddy">
                <button className={activeView === "chat" ? "active" : ""} onClick={() => setActiveView("chat")}>Мой AI Buddy</button>
                <button className={activeView === "curator" ? "active" : ""} onClick={() => setActiveView("curator")}>Панель куратора</button>
              </nav>
            )}
            {activeView === "curator" && employee?.role?.includes("Куратор") ? (
              <CuratorDashboard curator={employee} />
            ) : (
              <>
                <ContentHeader employee={employee} />
                <div className="app-content">
                  <Workspace userId={selectedUserId} />
                  <Chat messages={messages} onSend={sendHandler} isWaiting={isWaiting} connectionStatus={connectionStatus} />
                </div>
              </>
            )}
          </main>
        </>
      )}
    </div>
  );
}

export default App;
