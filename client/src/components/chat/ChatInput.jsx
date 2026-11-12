
import { useRef, useEffect, useCallback } from "react";

import "./Chat.css";

function ChatInput({ input, setInput, onSend, isWaiting }) {
    const textareaRef = useRef(null);

    const adjustHeight = useCallback(() => {
        const textarea = textareaRef.current;
        if (!textarea) return;

        textarea.style.height = "44px";
        textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`;
    }, []);

    useEffect(() => {
        const textarea = textareaRef.current;
        if (!textarea) return;

        const observer = new ResizeObserver(adjustHeight);
        observer.observe(textarea.parentElement);

        adjustHeight();

        return () => observer.disconnect();
    }, [adjustHeight]);

    useEffect(() => {
        adjustHeight();
    }, [input, adjustHeight]);

    function sendHandler(e) {
        e.preventDefault();

        if (isWaiting || !input.trim()) return;

        onSend(input);
        setInput("");

        requestAnimationFrame(adjustHeight);
    }

    return (
        <div>
            <form className="chat-input-area" onSubmit={sendHandler}>
                <button id="file-button" type="button">
                    <img src="paperclip.svg" />
                </button>

                <textarea
                    ref={textareaRef}
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                            e.preventDefault();
                            e.currentTarget.form.requestSubmit();
                        }
                    }}
                    placeholder="Напиши сообщение..."
                    rows={1}
                />

                <button
                    id="submit-button"
                    type="submit"
                    disabled={!input.trim() || isWaiting}
                >
                    <img src="send-button.svg" alt="Отправить" />
                </button>
            </form>
        </div>
    );
}

export default ChatInput;
