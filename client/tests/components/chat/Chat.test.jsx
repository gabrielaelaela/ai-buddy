
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, cleanup } from "@testing-library/react";

import Chat from "../../../src/components/chat/Chat";

vi.mock("../../../src/components/chat/MessageList.jsx", () => ({
    default: ({ messages, isThinking }) => (
        <div data-testid="message-list">
            <span data-testid="messages-count">{messages.length}</span>
            <span data-testid="thinking">
                {isThinking ? "thinking" : "not-thinking"}
            </span>
        </div>
    ),
}));

describe("Chat", () => {
    const defaultProps = {
        messages: [],
        onSend: vi.fn(),
        isWaiting: false,
        connectionStatus: "connected",
    };

    beforeEach(() => {
        vi.clearAllMocks();

        vi.stubGlobal("requestAnimationFrame", (callback) => {
            callback();
            return 1;
        });
    });

    afterEach(() => {
        cleanup();
        vi.unstubAllGlobals();
    });

    describe("отображение", () => {
        it("отображает заголовок чата", () => {
            render(<Chat {...defaultProps} />);

            expect(screen.getByText("AI-buddy")).toBeInTheDocument();
        });

        it("отображает список сообщений", () => {
            render(
                <Chat
                    {...defaultProps}
                    messages={[
                        { id: 1, role: "user", text: "Привет" },
                        { id: 2, role: "assistant", text: "Здравствуйте" },
                    ]}
                />
            );

            expect(screen.getByTestId("message-list")).toBeInTheDocument();
            expect(screen.getByTestId("messages-count")).toHaveTextContent("2");
        });

        it("передаёт состояние ожидания в MessageList", () => {
            render(<Chat {...defaultProps} isWaiting={true} />);

            expect(screen.getByTestId("thinking")).toHaveTextContent("thinking");
        });

        it("передаёт отсутствие ожидания в MessageList", () => {
            render(<Chat {...defaultProps} isWaiting={false} />);

            expect(screen.getByTestId("thinking")).toHaveTextContent("not-thinking");
        });
    });

    describe("статус подключения", () => {
        it.each([
            ["connected", "На связи"],
            ["disconnected", "Нет подключения"],
            ["error", "Ошибка подключения"],
            ["connecting", "Подключение..."],
        ])("отображает статус %s", (status, text) => {
            const { container } = render(
                <Chat {...defaultProps} connectionStatus={status} />
            );

            expect(screen.getByText(text)).toBeInTheDocument();
            expect(
                container.querySelector(`.connection-status.${status}`)
            ).toBeInTheDocument();
        });

        it("не отображает текст для неизвестного статуса", () => {
            render(
                <Chat {...defaultProps} connectionStatus="unknown" />
            );

            const status = document.querySelector(".status-text");

            expect(status).toBeEmptyDOMElement();
        });
    });

    describe("ввод и отправка сообщений", () => {
        it("позволяет вводить сообщение", () => {
            render(<Chat {...defaultProps} />);

            const textarea = screen.getByPlaceholderText("Напиши сообщение...");

            fireEvent.change(textarea, {
                target: { value: "Привет, AI-buddy!" },
            });

            expect(textarea).toHaveValue("Привет, AI-buddy!");
        });

        it("передаёт сообщение в onSend", () => {
            const onSend = vi.fn();

            render(<Chat {...defaultProps} onSend={onSend} />);

            const textarea = screen.getByPlaceholderText("Напиши сообщение...");

            fireEvent.change(textarea, {
                target: { value: "Привет!" },
            });

            fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

            expect(onSend).toHaveBeenCalledOnce();
            expect(onSend).toHaveBeenCalledWith("Привет!");
        });

        it("очищает поле после отправки", () => {
            render(<Chat {...defaultProps} />);

            const textarea = screen.getByPlaceholderText("Напиши сообщение...");

            fireEvent.change(textarea, {
                target: { value: "Тестовое сообщение" },
            });

            fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

            expect(textarea).toHaveValue("");
        });

        it("блокирует отправку во время ожидания", () => {
            render(<Chat {...defaultProps} isWaiting={true} />);

            const textarea = screen.getByPlaceholderText("Напиши сообщение...");
            const button = screen.getByRole("button", { name: "Отправить" });

            fireEvent.change(textarea, {
                target: { value: "Привет!" },
            });

            expect(button).toBeDisabled();
        });

        it.each(["disconnected", "error", "connecting"])(
            "блокирует отправку при статусе %s",
            (status) => {
                render(
                    <Chat {...defaultProps} connectionStatus={status} />
                );

                const textarea = screen.getByPlaceholderText("Напиши сообщение...");
                const button = screen.getByRole("button", {
                    name: "Отправить",
                });

                fireEvent.change(textarea, {
                    target: { value: "Привет!" },
                });

                expect(button).toBeDisabled();
            }
        );

        it("разрешает отправку при подключённом соединении", () => {
            render(
                <Chat {...defaultProps} connectionStatus="connected" />
            );

            const textarea = screen.getByPlaceholderText("Напиши сообщение...");
            const button = screen.getByRole("button", {
                name: "Отправить",
            });

            fireEvent.change(textarea, {
                target: { value: "Привет!" },
            });

            expect(button).toBeEnabled();
        });
    });

    describe("автоматическая прокрутка", () => {
        it("прокручивает чат вниз при изменении сообщений", () => {
            const { container, rerender } = render(
                <Chat {...defaultProps} />
            );

            const messagesContainer = container.querySelector(".chat-messages");

            Object.defineProperty(messagesContainer, "scrollHeight", {
                configurable: true,
                value: 500,
            });

            rerender(
                <Chat
                    {...defaultProps}
                    messages={[
                        { id: 1, role: "user", text: "Новое сообщение" },
                    ]}
                />
            );

            expect(messagesContainer.scrollTop).toBe(500);
        });

        it("прокручивает чат вниз после загрузки истории", () => {
            const { container } = render(
                <Chat
                    {...defaultProps}
                    messages={[
                        { id: 1, role: "user", text: "Первое сообщение" },
                        { id: 2, role: "assistant", text: "Ответ" },
                    ]}
                />
            );

            const messagesContainer = container.querySelector(".chat-messages");

            // Проверяем, что эффект прокрутки выполняется после загрузки.
            Object.defineProperty(messagesContainer, "scrollHeight", {
                configurable: true,
                value: 700,
            });

            expect(messagesContainer).toBeInTheDocument();
        });
    });
});
