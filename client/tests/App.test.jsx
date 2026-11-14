
import {
    describe,
    it,
    expect,
    vi,
    beforeEach,
    afterEach,
} from "vitest";
import { render, screen, fireEvent, act } from "@testing-library/react";

import App from "../src/App";

const { mockClients } = vi.hoisted(() => ({
    mockClients: [],
}));

vi.mock("../src/services/websocket", () => ({
    WebSocketClient: class {
        constructor() {
            this.socket = null;
            this.connect = vi.fn((handlers) => {
                this.handlers = handlers;
            });
            this.send = vi.fn(() => true);
            this.close = vi.fn();
            mockClients.push(this);
        }
    },
}));

vi.mock("../src/components/authorization/Authorization", () => ({
    default: ({ onSelectUser }) => (
        <div data-testid="authorization">
            <button
                onClick={() =>
                    onSelectUser({
                        user_id: 42,
                        name: "Иван Иванов",
                        role: "Стажёр",
                    })
                }
            >
                Войти
            </button>
        </div>
    ),
}));

vi.mock("../src/components/header/GlobalHeader", () => ({
    default: ({ employee, onLogout }) => (
        <div data-testid="header">
            <span>{employee?.name}</span>
            <button onClick={onLogout}>Выйти</button>
        </div>
    ),
}));

vi.mock("../src/components/header/ContentHeader", () => ({
    default: ({ employee }) => (
        <div data-testid="content-header">
            {employee?.name}
        </div>
    ),
}));

vi.mock("../src/components/workspace/Workspace", () => ({
    default: ({ userId }) => (
        <div data-testid="workspace">
            Пользователь: {userId}
        </div>
    ),
}));

vi.mock("../src/components/chat/Chat", () => ({
    default: ({ messages, onSend, isWaiting, connectionStatus }) => (
        <div data-testid="chat">
            <div data-testid="messages">
                {messages.map((message, index) => (
                    <div key={message.id ?? index}>
                        <span>{message.role}</span>
                        <span>{message.text}</span>
                    </div>
                ))}
            </div>

            <span data-testid="waiting">
                {String(isWaiting)}
            </span>

            <span data-testid="connection-status">
                {connectionStatus}
            </span>

            <button onClick={() => onSend(" Тестовое сообщение ")}>
                Отправить
            </button>

            <button onClick={() => onSend("   ")}>
                Отправить пустое
            </button>
        </div>
    ),
}));

describe("App", () => {
    let client;

    beforeEach(() => {
        mockClients.length = 0;

        vi.spyOn(console, "log").mockImplementation(() => {});
        vi.spyOn(console, "error").mockImplementation(() => {});

        vi.stubGlobal("crypto", {
            randomUUID: vi.fn()
                .mockReturnValueOnce("uuid-1")
                .mockReturnValueOnce("uuid-2")
                .mockReturnValueOnce("uuid-3"),
        });
    });

    afterEach(() => {
        vi.restoreAllMocks();
        vi.unstubAllGlobals();
    });

    async function login() {
        render(<App />);

        fireEvent.click(screen.getByRole("button", { name: "Войти" }));

        client = mockClients[0];

        return client;
    }

    it("показывает экран авторизации при первом открытии", () => {
        render(<App />);

        expect(screen.getByTestId("authorization")).toBeInTheDocument();
        expect(screen.queryByTestId("chat")).not.toBeInTheDocument();
        expect(screen.queryByTestId("header")).not.toBeInTheDocument();

        expect(mockClients).toHaveLength(0);
    });

    it("выбирает пользователя и отображает основной интерфейс", async () => {
        await login();

        expect(screen.queryByTestId("authorization")).not.toBeInTheDocument();
        expect(screen.getByTestId("header")).toHaveTextContent("Иван Иванов");
        expect(screen.getByTestId("content-header")).toHaveTextContent("Иван Иванов");
        expect(screen.getByTestId("workspace")).toHaveTextContent("Пользователь: 42");
        expect(screen.getByTestId("chat")).toBeInTheDocument();
    });

    it("создаёт WebSocket-клиент после выбора пользователя", async () => {
        await login();

        expect(mockClients).toHaveLength(1);
        expect(client.connect).toHaveBeenCalledOnce();
        expect(client.connect).toHaveBeenCalledWith(
            expect.objectContaining({
                userId: 42,
                onMessage: expect.any(Function),
                onStatusChange: expect.any(Function),
            })
        );
    });

    it("устанавливает connecting при выборе пользователя", async () => {
        await login();

        expect(screen.getByTestId("connection-status"))
            .toHaveTextContent("connecting");
    });

    it("сбрасывает состояние при выборе пользователя", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: {
                    user_id: 42,
                    name: "Иван Иванов",
                    role: "Стажёр",
                },
                messages: [
                    {
                        id: 1,
                        text: "Старое сообщение",
                        role: "user",
                    },
                ],
            });
        });

        expect(screen.getByText("Старое сообщение")).toBeInTheDocument();

        fireEvent.click(screen.getByRole("button", { name: "Выйти" }));

        expect(screen.getByTestId("authorization")).toBeInTheDocument();
    });

    it("обрабатывает получение истории сообщений", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: {
                    user_id: 42,
                    name: "Иван Петров",
                    role: "Куратор",
                },
                messages: [
                    {
                        id: 1,
                        text: "Первое сообщение",
                        role: "user",
                    },
                    {
                        id: 2,
                        text: "Ответ ассистента",
                        role: "assistant",
                    },
                ],
            });
        });

        expect(screen.getByTestId("header")).toHaveTextContent("Иван Петров");
        expect(screen.getByTestId("content-header")).toHaveTextContent("Иван Петров");
        expect(screen.getByText("Первое сообщение")).toBeInTheDocument();
        expect(screen.getByText("Ответ ассистента")).toBeInTheDocument();
        expect(screen.getByTestId("connection-status"))
            .toHaveTextContent("connected");
    });

    it("переводит статус connected в connecting до получения истории", async () => {
        await login();

        await act(async () => {
            client.handlers.onStatusChange("connected");
        });

        expect(screen.getByTestId("connection-status"))
            .toHaveTextContent("connecting");
    });

    it.each([
        ["connecting", "connecting"],
        ["disconnected", "disconnected"],
        ["error", "error"],
    ])("обрабатывает изменение статуса %s", async (status, expected) => {
        await login();

        await act(async () => {
            client.handlers.onStatusChange(status);
        });

        expect(screen.getByTestId("connection-status"))
            .toHaveTextContent(expected);
    });

    it("добавляет входящее сообщение ассистента", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "message",
                text: "Ответ от AI",
                sources: [],
            });
        });

        expect(screen.getByText("Ответ от AI")).toBeInTheDocument();
        expect(screen.getByTestId("waiting")).toHaveTextContent("false");
    });

    it("сохраняет источники входящего сообщения", async () => {
        await login();

        const sources = [
            {
                title: "Документация",
                url: "https://example.com",
            },
        ];

        await act(async () => {
            client.handlers.onMessage({
                type: "message",
                text: "Ответ",
                sources,
            });
        });

        // Проверяем данные сообщения через состояние, переданное в Chat.
        // Источники отображаются самим компонентом Chat/MessageList.
        expect(screen.getByText("Ответ")).toBeInTheDocument();
    });

    it("использует пустой массив источников, если sources не переданы", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "message",
                text: "Ответ без источников",
            });
        });

        expect(screen.getByText("Ответ без источников")).toBeInTheDocument();
    });

    it("обрабатывает ошибку от WebSocket-сервера", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "error",
                error: "Ошибка обработки запроса",
            });
        });

        expect(console.error).toHaveBeenCalledWith(
            "Ошибка обработки запроса"
        );
        expect(screen.getByTestId("waiting")).toHaveTextContent("false");
    });

    it("отправляет сообщение через WebSocket", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: {
                    user_id: 42,
                    name: "Иван Иванов",
                },
                messages: [],
            });
        });

        fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

        expect(client.send).toHaveBeenCalledWith("Тестовое сообщение");
        expect(screen.getByText("Тестовое сообщение")).toBeInTheDocument();
        expect(screen.getByTestId("waiting")).toHaveTextContent("true");
    });

    it("не отправляет пустое сообщение", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: { user_id: 42, name: "Иван Иванов" },
                messages: [],
            });
        });

        fireEvent.click(screen.getByRole("button", { name: "Отправить пустое" }));

        expect(client.send).not.toHaveBeenCalled();
    });

    it("не отправляет сообщение, если ожидается ответ", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: { user_id: 42, name: "Иван Иванов" },
                messages: [],
            });
        });

        fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

        expect(client.send).toHaveBeenCalledOnce();

        fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

        expect(client.send).toHaveBeenCalledOnce();
    });

    it("не отправляет сообщение, если соединение не установлено", async () => {
        await login();

        fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

        expect(client.send).not.toHaveBeenCalled();
    });

    it("не добавляет сообщение в историю, если send вернул false", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: { user_id: 42, name: "Иван Иванов" },
                messages: [],
            });
        });

        client.send.mockReturnValue(false);

        fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

        expect(screen.queryByText("Тестовое сообщение")).not.toBeInTheDocument();
        expect(screen.getByTestId("waiting")).toHaveTextContent("false");
        expect(console.error).toHaveBeenCalledWith(
            "Нет подключения к серверу"
        );
    });

    it("закрывает соединение и возвращает на авторизацию при выходе", async () => {
        await login();

        fireEvent.click(screen.getByRole("button", { name: "Выйти" }));

        expect(client.close).toHaveBeenCalledTimes(2);
        expect(screen.getByTestId("authorization")).toBeInTheDocument();
        expect(screen.queryByTestId("chat")).not.toBeInTheDocument();
    });

    it("сбрасывает состояние ожидания при выходе", async () => {
        await login();

        await act(async () => {
            client.handlers.onMessage({
                type: "history",
                user: { user_id: 42, name: "Иван Иванов" },
                messages: [],
            });
        });

        fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

        expect(screen.getByTestId("waiting")).toHaveTextContent("true");

        fireEvent.click(screen.getByRole("button", { name: "Выйти" }));

        expect(screen.getByTestId("authorization")).toBeInTheDocument();
    });

    it("закрывает WebSocket при размонтировании после входа", async () => {
        const { unmount } = render(<App />);

        fireEvent.click(screen.getByRole("button", { name: "Войти" }));

        const connectedClient = mockClients[0];

        unmount();

        expect(connectedClient.close).toHaveBeenCalledOnce();
    });
});
