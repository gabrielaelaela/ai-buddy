import { useState, useEffect, useRef } from 'react';

import "./Chat.css";
import ChatInput from './ChatInput';
import AgentStatus from './AgentStatus';
import MessageList from './MessageList';

function Chat({ messages, onSend, isWaiting, connectionStatus }) {
    const [input, setInput] = useState("");

    return (
        <div className="chat">
            <header>
                AI Buddy
            </header>

            <div>
                <span>Статус: {connectionStatus || "ожидание подключения..."}</span>
            </div>

            <div className='chat-messages'>
                <MessageList messages={messages} />
            </div>

            <ChatInput input={input} setInput={setInput} onSend={onSend} isWaiting={isWaiting} />
        </div>
    )
}

export default Chat