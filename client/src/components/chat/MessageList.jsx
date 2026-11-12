
import "./Chat.css";

function MessageList({ messages }) {
    return (
        <div className="message-list">
            {messages.length === 0 ? (
                <div>
                    <h2>Чем могу помочь?</h2>
                    <p>Напишите задачу, и я помогу её выполнить</p>
                </div>
            ) : (
                messages.map((message) => (
                    <div
                        key={message.id}
                        className={`message message-${message.role}`}
                    >
                        {message.role === "assistant" && (
                            <div className="message-avatar">
                                <img src="bot-icon.svg" />
                            </div>
                        )}
                        <div className="message-body">
                            <div className="message-content">
                                {message.text}
                            </div>

                            <div className="message-time">
                                {message.createdAt
                                    ? new Date(message.createdAt).toLocaleTimeString("ru-RU", {
                                        hour: "2-digit",
                                        minute: "2-digit"
                                    })
                                    : ""}
                            </div>
                        </div>
                    </div>
                ))
            )}
        </div>
    );
}

export default MessageList;
