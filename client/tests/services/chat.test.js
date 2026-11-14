
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";

import { sendMessage } from "../../src/services/chat";

describe("sendMessage", () => {
    beforeEach(() => {
        vi.stubGlobal("fetch", vi.fn());
    });

    afterEach(() => {
        vi.unstubAllGlobals();
    });

    it("отправляет POST-запрос на правильный URL", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ reply: "Привет!" }),
        });

        await sendMessage("Привет");

        expect(fetch).toHaveBeenCalledWith(
            "http://localhost:8000/chat",
            expect.objectContaining({
                method: "POST",
            })
        );
    });

    it("отправляет сообщение в JSON", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ reply: "Ответ" }),
        });

        await sendMessage("Тестовое сообщение");

        expect(fetch).toHaveBeenCalledWith(
            expect.any(String),
            expect.objectContaining({
                body: JSON.stringify({
                    message: "Тестовое сообщение",
                }),
            })
        );
    });

    it("устанавливает Content-Type application/json", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ reply: "Ответ" }),
        });

        await sendMessage("Привет");

        expect(fetch.mock.calls[0][1].headers).toEqual({
            "Content-Type": "application/json",
        });
    });

    it("возвращает reply из ответа сервера", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({
                reply: "Здравствуйте!",
            }),
        });

        const result = await sendMessage("Привет");

        expect(result).toBe("Здравствуйте!");
    });

    it("вызывает response.json для получения ответа", async () => {
        const json = vi.fn().mockResolvedValue({
            reply: "Ответ",
        });

        fetch.mockResolvedValue({
            ok: true,
            json,
        });

        await sendMessage("Привет");

        expect(json).toHaveBeenCalledOnce();
    });

    it("выбрасывает ошибку при HTTP 400", async () => {
        fetch.mockResolvedValue({
            ok: false,
            status: 400,
        });

        await expect(sendMessage("Привет")).rejects.toThrow(
            "Ошибка сервера: 400"
        );
    });

    it("выбрасывает ошибку при HTTP 500", async () => {
        fetch.mockResolvedValue({
            ok: false,
            status: 500,
        });

        await expect(sendMessage("Привет")).rejects.toThrow(
            "Ошибка сервера: 500"
        );
    });

    it("не вызывает response.json при HTTP-ошибке", async () => {
        const json = vi.fn();

        fetch.mockResolvedValue({
            ok: false,
            status: 500,
            json,
        });

        await expect(sendMessage("Привет")).rejects.toThrow();

        expect(json).not.toHaveBeenCalled();
    });

    it("передаёт ошибку при неудачном сетевом запросе", async () => {
        fetch.mockRejectedValue(new Error("Network Error"));

        await expect(sendMessage("Привет")).rejects.toThrow(
            "Network Error"
        );
    });

    it("передаёт ошибку при некорректном JSON", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockRejectedValue(
                new SyntaxError("Invalid JSON")
            ),
        });

        await expect(sendMessage("Привет")).rejects.toThrow(
            "Invalid JSON"
        );
    });
});
