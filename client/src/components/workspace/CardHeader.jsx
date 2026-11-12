import "./Workspace.css";

function CardHeader({ checklist, nameid, onClick, selected }) {

    return (
        <div
            className={`workspace-card ${selected === nameid ? "workspace-card-active" : ""}`}
            onClick={() => onClick(nameid)}
        >
            <div className="workspace-card-header">
                <div className="workspace-card-title">
                    <img src={checklist.icon} />
                    <h3>{checklist.title}</h3>
                </div>

                <span className="workspace-percent">
                    {checklist.percent}%
                </span>
            </div>

            <div className="progress-bar">
                <div
                    className="progress-fill"
                    style={{ width: checklist.percent + "%" }}
                ></div>
            </div>
        </div>
    );
}

export default CardHeader;