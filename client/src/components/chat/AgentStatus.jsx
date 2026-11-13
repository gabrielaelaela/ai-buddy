import "./Chat.css";

function AgentStatus() {
    return (
        <div className="message message-assistant">
            <div className="message-avatar">
                <img src="bot-icon.svg" alt="AI" />
            </div>

            <div className="message-body">
                <div className="message-content agent-status">
                    <span>AI-buddy печатает</span>
                    <span className="animate-dots">
                        <span>.</span>
                        <span>.</span>
                        <span>.</span>
                    </span>
                </div>
            </div>
        </div>
    );
}

export default AgentStatus;