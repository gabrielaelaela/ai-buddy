import { useState, useEffect, useRef } from 'react';

import "./Chat.css";
import ChatInput from './ChatInput';
import MessageList from './MessageList';

function Chat({ messages, onSend, isWaiting, connectionStatus }) {
    const [input, setInput] = useState("");
    const messagesRef = useRef(null);

    useEffect(() => {
        // После загрузки истории или нового сообщения показываем конец переписки
        const container = messagesRef.current;
        if (container) container.scrollTop = container.scrollHeight;
    }, [messages]);

    return (
        <div className="chat">
            <div className="chat-header">
                <div className="chat-header-img">
                    <img 
                        src='bot-icon.svg'
                    />
                </div>
                <div>
                    <h3>AI-buddy</h3>
                    <div className={`connection-status ${connectionStatus}`}>
                        <span className="status-indicator"></span>

                        <span className="status-text">
                        {connectionStatus === "connected" && "На связи"}
                        {connectionStatus === "disconnected" && "Нет подключения"}
                        {connectionStatus === "error" && "Ошибка подключения"}
                        {connectionStatus === "connecting" && "Подключение..."}
                        </span>
                    </div>
                </div>
                
            </div>

            <div className='chat-messages' ref={messagesRef}>
                <MessageList messages={messages} isThinking={isWaiting} />
            </div>

            <ChatInput input={input} setInput={setInput} onSend={onSend} isWaiting={isWaiting || connectionStatus !== "connected"} />
        </div>
    )
}

export default Chat
