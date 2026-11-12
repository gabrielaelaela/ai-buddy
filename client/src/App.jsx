
import { useState, useEffect, useRef } from "react";
import "./App.css";

import Header from "./components/header/GlobalHeader";
import ContentHeader from "./components/header/ContentHeader";
import Chat from "./components/chat/Chat";
import Workspace from "./components/workspace/Workspace";
import { WebSocketClient } from "./services/websocket";

function App() {
  const [messages, setMessages] = useState(() => [
    {
      id: "welcome",
      text: "Привет, Анна! Добро пожаловать в команду Платформы! \n\nТы — стажёр backend-разработки. \n\nТвоя команда: Платформа. \nТвой бадди: Мария. \nТвой руководитель: Алексей. \n\nЯ помогу пройти чек-листы, разобраться в инструментах и найти нужные инструкции.",
      role: "assistant",
      createdAt: new Date().toISOString()
    }
  ]);

  const [isWaiting, setWaiting] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState("disconnected");

  const socketRef = useRef(null);

  useEffect(() => {
    const client = new WebSocketClient();
    socketRef.current = client;

    client.connect({
      onMessage: (data) => {
        if (data.type === "history") {
          setMessages((prev) => {
            const existingIds = new Set(prev.map((msg) => msg.id));

            const newMessages = data.messages.filter(
              (msg) => !existingIds.has(msg.id)
            );

            return [...prev, ...newMessages];
          });

          setConnectionStatus("connected");
          return;
        }
        if (data.type === "message") {
          setMessages((prev) => [
            ...prev,
            {
              id: crypto.randomUUID(),
              text: data.text,
              role: "assistant",
              createdAt: new Date().toISOString()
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
        setConnectionStatus(status === "connected" ? "connecting" : status);
      },
    });

    return () => {
      client.close();
      socketRef.current = null;
    };
  }, []);

  function sendHandler(message) {
    const text = message.trim();

    if (!text || isWaiting || connectionStatus !== "connected") return;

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
        createdAt: new Date().toISOString()
      },
    ]);

    setWaiting(true);
  }

  return (
    <div className="app">
      <Header />
      
      <main className="app-main">
        <ContentHeader />

        <div className="app-content">
          <Workspace />

          <Chat
            messages={messages}
            onSend={sendHandler}
            isWaiting={isWaiting}
            connectionStatus={connectionStatus}
          />
        </div>
        
      </main>
    </div>
  );
}

export default App;
