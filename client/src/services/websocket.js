
const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
const host = window.location.hostname;

const WS_URL = `${protocol}//${host}:${import.meta.env.VITE_API_PORT || "8000"}/ws`;

export class WebSocketClient {
  constructor() {
    this.socket = null;
    this.onMessage = null;
    this.onStatusChange = null;
  }

  connect({ userId, onMessage, onStatusChange }) {
    this.onMessage = onMessage;
    this.onStatusChange = onStatusChange;

    this.onStatusChange?.("connecting");

    const socket = new WebSocket(
      `${WS_URL}?user_id=${encodeURIComponent(userId)}`
    );

    this.socket = socket;

    socket.onopen = () => {
      if (this.socket !== socket) return;

      console.log("WebSocket connected");
      this.onStatusChange?.("connected");
    };

    socket.onmessage = (event) => {
      if (this.socket !== socket) return;

      try {
        const data = JSON.parse(event.data);
        this.onMessage?.(data);
      } catch (error) {
        console.error("Invalid WebSocket message:", error);
      }
    };

    socket.onclose = () => {
      if (this.socket !== socket) return;

      console.log("WebSocket disconnected");
      this.onStatusChange?.("disconnected");
      this.socket = null;
    };

    socket.onerror = (error) => {
      if (this.socket !== socket) return;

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
    const socket = this.socket;
    this.socket = null;

    if (socket) {
      socket.close();
    }
  }
}
