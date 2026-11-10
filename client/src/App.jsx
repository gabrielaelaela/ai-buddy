
import { useState, useEffect, useRef } from "react";
import "./App.css";

import Sidebar from "./components/sidebar/Sidebar";
import Chat from "./components/chat/Chat";
import Workspace from "./components/workspace/Workspace";
import { WebSocketClient } from "./services/websocket";

function App() {
    const [messages, setMessages] = useState([]);
    const [isWaiting, setWaiting] = useState(false);
    const [connectionStatus, setConnectionStatus] = useState("disconnected");

    const socketRef = useRef(null);

    useEffect(() => {
        const client = new WebSocketClient();
        socketRef.current = client;

        client.connect({
            onMessage: (data) => {
                if (data.type === "message") {
                    setMessages((prev) => [
                        ...prev,
                        {
                            id: crypto.randomUUID(),
                            text: data.text,
                            role: "assistant",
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
                setConnectionStatus(status);
            },
        });

        return () => {
            client.close();
            socketRef.current = null;
        };
    }, []);

    function sendHandler(message) {
        const text = message.trim();

        if (!text || isWaiting) return;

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
            },
        ]);

        setWaiting(true);
    }

    return (
        <div className="app">
            <Sidebar />

            <main className="app-main">
                <Chat
                    messages={messages}
                    onSend={sendHandler}
                    isWaiting={isWaiting}
                    connectionStatus={connectionStatus}
                />

                <Workspace />
            </main>
        </div>
    );
}

export default App;
