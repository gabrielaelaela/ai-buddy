import "./Chat.css";

function MessageList({ messages }) {
    return (
        <div>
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
                        <div className="message-content">
                            {message.text}
                        </div>
                    </div>
                ))
            )}
        </div>
    );
}

export default MessageList;