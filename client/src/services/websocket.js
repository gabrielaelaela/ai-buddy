export class WebSocketClient {
  constructor(url) {
    this.socket = new WebSocket(url);
  }

  connect({ onOpen, onMessage, onClose, onError }) {
    this.socket.onopen = onOpen;
    this.socket.onmessage = onMessage;
    this.socket.onclose = onClose;
    this.socket.onError = onError;
  }

  send(message) {
    if (this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(message);
    }
  }

  close() {
    this.socket.close();
  }
}