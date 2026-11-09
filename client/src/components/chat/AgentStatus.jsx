import "./Chat.css";

function AgentStatus() {
    return (
        <div className="agent-status">
            <span>Думаю</span>
            <span className="animate-dots text-3xl pb-3">
                <span>.</span>
                <span>.</span>
                <span>.</span>
            </span>
        </div>
    )
}

export default AgentStatus;