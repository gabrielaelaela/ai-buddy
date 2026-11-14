
import {
    describe,
    it,
    expect,
    vi,
    beforeEach,
    afterEach,
} from "vitest";

import { WebSocketClient } from "../../src/services/websocket";

class MockWebSocket {
    static CONNECTING = 0;
    static OPEN = 1;
    static CLOSING = 2;
    static CLOSED = 3;

    constructor(url) {
        this.url = url;
        this.readyState = MockWebSocket.CONNECTING;
        this.send = vi.fn();
        this.close = vi.fn();
    }
}

describe("WebSocketClient", () => {
    let client;
    let sockets;

    beforeEach(() => {
        sockets = [];

        class WebSocketMock extends MockWebSocket {
            constructor(url) {
                super(url);
                sockets.push(this);
            }
        }

        WebSocketMock.CONNECTING = 0;
        WebSocketMock.OPEN = 1;
        WebSocketMock.CLOSING = 2;
        WebSocketMock.CLOSED = 3;

        vi.stubGlobal("WebSocket", WebSocketMock);
        client = new WebSocketClient();
    });

    afterEach(() => {
        vi.restoreAllMocks();
        vi.unstubAllGlobals();
    });

    it("создаёт клиент без активного соединения и обработчиков", () => {
        expect(client.socket).toBeNull();
        expect(client.onMessage).toBeNull();
        expect(client.onStatusChange).toBeNull();
    });

    it("создаёт WebSocket с правильным URL", () => {
        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange: vi.fn(),
        });

        expect(sockets).toHaveLength(1);
        expect(sockets[0].url).toBe(
            "ws://localhost:8000/ws?user_id=42"
        );
    });

    it("кодирует userId в URL", () => {
        client.connect({
            userId: "user 42",
            onMessage: vi.fn(),
            onStatusChange: vi.fn(),
        });

        expect(sockets[0].url).toContain(
            "user_id=user%2042"
        );
    });

    it("сохраняет переданные обработчики", () => {
        const onMessage = vi.fn();
        const onStatusChange = vi.fn();

        client.connect({
            userId: 42,
            onMessage,
            onStatusChange,
        });

        expect(client.onMessage).toBe(onMessage);
        expect(client.onStatusChange).toBe(onStatusChange);
    });

    it("устанавливает статус connecting при подключении", () => {
        const onStatusChange = vi.fn();

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        expect(onStatusChange).toHaveBeenCalledWith("connecting");
    });

    it("сохраняет созданный сокет", () => {
        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange: vi.fn(),
        });

        expect(client.socket).toBe(sockets[0]);
    });

    it("устанавливает статус connected при открытии соединения", () => {
        const onStatusChange = vi.fn();

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        sockets[0].onopen();

        expect(onStatusChange).toHaveBeenLastCalledWith("connected");
    });

    it("не обрабатывает onopen старого сокета после переподключения", () => {
        const onStatusChange = vi.fn();

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        const oldSocket = sockets[0];

        client.connect({
            userId: 43,
            onMessage: vi.fn(),
            onStatusChange,
        });

        onStatusChange.mockClear();

        oldSocket.onopen();

        expect(onStatusChange).not.toHaveBeenCalled();
    });

    it("передаёт полученное JSON-сообщение в onMessage", () => {
        const onMessage = vi.fn();

        client.connect({
            userId: 42,
            onMessage,
            onStatusChange: vi.fn(),
        });

        sockets[0].onmessage({
            data: JSON.stringify({
                type: "message",
                text: "Привет!",
            }),
        });

        expect(onMessage).toHaveBeenCalledWith({
            type: "message",
            text: "Привет!",
        });
    });

    it("обрабатывает несколько входящих сообщений", () => {
        const onMessage = vi.fn();

        client.connect({
            userId: 42,
            onMessage,
            onStatusChange: vi.fn(),
        });

        sockets[0].onmessage({
            data: JSON.stringify({ text: "Первое" }),
        });

        sockets[0].onmessage({
            data: JSON.stringify({ text: "Второе" }),
        });

        expect(onMessage).toHaveBeenCalledTimes(2);
    });

    it("не вызывает onMessage при некорректном JSON", () => {
        const onMessage = vi.fn();
        vi.spyOn(console, "error").mockImplementation(() => {});

        client.connect({
            userId: 42,
            onMessage,
            onStatusChange: vi.fn(),
        });

        sockets[0].onmessage({
            data: "invalid json",
        });

        expect(onMessage).not.toHaveBeenCalled();
        expect(console.error).toHaveBeenCalledWith(
            "Invalid WebSocket message:",
            expect.any(SyntaxError)
        );
    });

    it("не обрабатывает сообщения старого сокета", () => {
        const onMessage = vi.fn();

        client.connect({
            userId: 42,
            onMessage,
            onStatusChange: vi.fn(),
        });

        const oldSocket = sockets[0];

        client.connect({
            userId: 43,
            onMessage,
            onStatusChange: vi.fn(),
        });

        oldSocket.onmessage({
            data: JSON.stringify({ text: "Старое сообщение" }),
        });

        expect(onMessage).not.toHaveBeenCalled();
    });

    it("устанавливает статус disconnected при закрытии соединения", () => {
        const onStatusChange = vi.fn();

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        sockets[0].onclose();

        expect(onStatusChange).toHaveBeenLastCalledWith("disconnected");
        expect(client.socket).toBeNull();
    });

    it("не обрабатывает onclose старого сокета", () => {
        const onStatusChange = vi.fn();

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        const oldSocket = sockets[0];

        client.connect({
            userId: 43,
            onMessage: vi.fn(),
            onStatusChange,
        });

        onStatusChange.mockClear();

        oldSocket.onclose();

        expect(onStatusChange).not.toHaveBeenCalled();
        expect(client.socket).toBe(sockets[1]);
    });

    it("устанавливает статус error при ошибке соединения", () => {
        const onStatusChange = vi.fn();
        const error = new Error("Connection failed");

        vi.spyOn(console, "error").mockImplementation(() => {});

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        sockets[0].onerror(error);

        expect(onStatusChange).toHaveBeenLastCalledWith("error");
        expect(console.error).toHaveBeenCalledWith(
            "WebSocket error:",
            error
        );
    });

    it("не обрабатывает onerror старого сокета", () => {
        const onStatusChange = vi.fn();

        vi.spyOn(console, "error").mockImplementation(() => {});

        client.connect({
            userId: 42,
            onMessage: vi.fn(),
            onStatusChange,
        });

        const oldSocket = sockets[0];

        client.connect({
            userId: 43,
            onMessage: vi.fn(),
            onStatusChange,
        });

        onStatusChange.mockClear();

        oldSocket.onerror(new Error("Old connection error"));

        expect(onStatusChange).not.toHaveBeenCalled();
    });

    it("не вызывает обработчики, если они не переданы", () => {
        expect(() => {
            client.connect({
                userId: 42,
            });

            sockets[0].onopen();
            sockets[0].onmessage({
                data: JSON.stringify({ text: "Привет" }),
            });
            sockets[0].onclose();
        }).not.toThrow();
    });

    describe("send", () => {
        it("отправляет сообщение в JSON при открытом соединении", () => {
            client.connect({
                userId: 42,
                onMessage: vi.fn(),
                onStatusChange: vi.fn(),
            });

            const socket = sockets[0];
            socket.readyState = WebSocket.OPEN;

            const result = client.send("Привет!");

            expect(socket.send).toHaveBeenCalledWith(
                JSON.stringify({
                    type: "message",
                    text: "Привет!",
                })
            );
            expect(result).toBe(true);
        });

        it("возвращает false, если соединение не открыто", () => {
            const errorSpy = vi
                .spyOn(console, "error")
                .mockImplementation(() => {});

            client.connect({
                userId: 42,
                onMessage: vi.fn(),
                onStatusChange: vi.fn(),
            });

            const result = client.send("Привет!");

            expect(result).toBe(false);
            expect(sockets[0].send).not.toHaveBeenCalled();
            expect(errorSpy).toHaveBeenCalledWith(
                "WebSocket is not connected"
            );
        });

        it("возвращает false, если сокет отсутствует", () => {
            const errorSpy = vi
                .spyOn(console, "error")
                .mockImplementation(() => {});

            expect(client.send("Привет!")).toBe(false);

            expect(errorSpy).toHaveBeenCalledWith(
                "WebSocket is not connected"
            );
        });

        it("не отправляет сообщение при закрытом соединении", () => {
            const errorSpy = vi
                .spyOn(console, "error")
                .mockImplementation(() => {});

            client.connect({
                userId: 42,
                onMessage: vi.fn(),
                onStatusChange: vi.fn(),
            });

            const socket = sockets[0];
            socket.readyState = WebSocket.CLOSED;

            expect(client.send("Привет!")).toBe(false);
            expect(socket.send).not.toHaveBeenCalled();
            expect(errorSpy).toHaveBeenCalled();
        });
    });

    describe("close", () => {
        it("закрывает активный сокет", () => {
            client.connect({
                userId: 42,
                onMessage: vi.fn(),
                onStatusChange: vi.fn(),
            });

            const socket = sockets[0];

            client.close();

            expect(socket.close).toHaveBeenCalledOnce();
        });

        it("сбрасывает ссылку на сокет", () => {
            client.connect({
                userId: 42,
                onMessage: vi.fn(),
                onStatusChange: vi.fn(),
            });

            client.close();

            expect(client.socket).toBeNull();
        });

        it("не вызывает ошибку, если сокет отсутствует", () => {
            expect(() => client.close()).not.toThrow();
            expect(client.socket).toBeNull();
        });

        it("не обрабатывает onclose после вызова close", () => {
            const onStatusChange = vi.fn();

            client.connect({
                userId: 42,
                onMessage: vi.fn(),
                onStatusChange,
            });

            const socket = sockets[0];

            client.close();
            onStatusChange.mockClear();

            socket.onclose();

            expect(onStatusChange).not.toHaveBeenCalled();
            expect(client.socket).toBeNull();
        });
    });
});
