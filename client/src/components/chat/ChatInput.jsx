
import "./Chat.css";

function ChatInput({ input, setInput, onSend, isWaiting }) {
    function sendHandler(e) {
        e.preventDefault();

        if (isWaiting || !input.trim()) return;

        onSend(input);
        setInput("");
    }

    return (
        <div>
            <form className="chat-input-area" onSubmit={sendHandler}>
                <textarea
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                            e.preventDefault();
                            e.currentTarget.form.requestSubmit();
                        }
                    }}
                    placeholder="Напишите сообщение..."
                    rows={1}
                />

                <button
                    type="submit"
                    disabled={!input.trim() || isWaiting}
                >
                    {isWaiting ? "Отправка..." : "Отправить"}
                </button>
            </form>
        </div>
    );
}

export default ChatInput;
