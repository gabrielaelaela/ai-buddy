
const WS_URL = "ws://localhost:8000/ws";

export class WebSocketClient {
    constructor() {
        this.socket = null;
        this.onMessage = null;
        this.onStatusChange = null;
    }

    connect({ onMessage, onStatusChange }) {
        this.onMessage = onMessage;
        this.onStatusChange = onStatusChange;

        this.socket = new WebSocket(WS_URL);

        this.socket.onopen = () => {
            console.log("WebSocket connected");
            this.onStatusChange?.("connected");
        };

        this.socket.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.onMessage?.(data);
            } catch (error) {
                console.error("Invalid WebSocket message:", error);
            }
        };

        this.socket.onclose = () => {
            console.log("WebSocket disconnected");
            this.onStatusChange?.("disconnected");
        };

        this.socket.onerror = (error) => {
            console.error("WebSocket error:", error);
            this.onStatusChange?.("error");
        };
    }

    send(message) {
        if (this.socket?.readyState !== WebSocket.OPEN) {
            console.error("WebSocket is not connected");
            return false;
        }

        this.socket.send(JSON.stringify({
            type: "message",
            text: message,
        }));

        return true;
    }

    close() {
        this.socket?.close();
        this.socket = null;
    }
}
