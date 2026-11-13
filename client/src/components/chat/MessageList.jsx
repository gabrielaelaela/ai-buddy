
import "./Chat.css";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import AgentStatus from "./AgentStatus";

function removeSourcesSection(text) {
    if (!text) return "";

    // Удаляем последний раздел «Источники» из текста ответа.
    // Отдельный блок Sources ниже отвечает за отображение ссылок.
    return text.replace(
        /\n{0,2}#{0,3}\s*Источники\s*:?\s*\n[\s\S]*$/i,
        ""
    ).trim();
}

function Sources({ sources }) {
    if (!sources || sources.length === 0) return null;

    return (
        <div className="message-sources">
            <div className="sources-title">Источники</div>

            <ul className="sources-list">
                {sources.map((source, index) => (
                    <li key={`${source.source_type}-${index}`}>
                        {source.url ? (
                            <a
                                href={source.url}
                                target="_blank"
                                rel="noopener noreferrer"
                            >
                                {source.title}
                                <span className="source-link-icon"></span>
                            </a>
                        ) : (
                            <span className="source-name">
                                {source.title}
                            </span>
                        )}
                    </li>
                ))}
            </ul>
        </div>
    );
}

function MessageList({ messages, isThinking }) {
    return (
        <div className="message-list">
            {messages.length === 0 ? (
                <div>
                    <h2>Загрузка чата ...</h2>
                </div>
            ) : (
                messages.map((message) => (
                    <div
                        key={message.id}
                        className={`message message-${message.role}`}
                    >
                        {message.role === "assistant" && (
                            <div className="message-avatar">
                                <img src="bot-icon.svg" alt="AI" />
                            </div>
                        )}

                        <div className="message-body">
                            
                            <div className="message-content">
                                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                                    {message.role === "assistant"
                                        ? removeSourcesSection(message.text)
                                        : message.text || ""}
                                </ReactMarkdown>

                                {message.role === "assistant" && (
                                    <Sources sources={message.sources} />
                                )}
                            </div>

                            <div className="message-time">
                                {message.createdAt
                                    ? new Date(message.createdAt).toLocaleTimeString(
                                        "ru-RU",
                                        {
                                            hour: "2-digit",
                                            minute: "2-digit",
                                        }
                                    )
                                    : ""}
                            </div>
                        </div>
                    </div>
                ))
            )}

            
                                
            {isThinking && <AgentStatus />}

        </div>
    );
}

export default MessageList;
