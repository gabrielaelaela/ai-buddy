
import {
    describe,
    it,
    expect,
    vi,
    beforeEach,
    afterEach,
} from "vitest";

import {
    getChecklists,
    setStepCompleted,
} from "../../src/services/checklists";

describe("getChecklists", () => {
    beforeEach(() => {
        vi.stubGlobal("fetch", vi.fn());
    });

    afterEach(() => {
        vi.unstubAllGlobals();
    });

    it("отправляет GET-запрос на /checklists", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue([]),
        });

        await getChecklists(42);

        expect(fetch).toHaveBeenCalledWith(
            expect.any(URL),
            expect.objectContaining({})
        );

        const [url] = fetch.mock.calls[0];

        expect(url.pathname).toBe("/checklists");
        expect(url.port).toBe("8000");
    });

    it("передаёт user_id в query-параметрах", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue([]),
        });

        await getChecklists(42);

        const [url] = fetch.mock.calls[0];

        expect(url.searchParams.get("user_id")).toBe("42");
    });

    it("передаёт AbortSignal в fetch", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue([]),
        });

        const controller = new AbortController();

        await getChecklists(42, controller.signal);

        expect(fetch.mock.calls[0][1]).toEqual({
            signal: controller.signal,
        });
    });

    it("возвращает данные чек-листов", async () => {
        const checklists = [
            { id: 1, title: "Адаптация" },
            { id: 2, title: "Обучение" },
        ];

        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue(checklists),
        });

        const result = await getChecklists(42);

        expect(result).toEqual(checklists);
    });

    it("вызывает response.json для получения данных", async () => {
        const json = vi.fn().mockResolvedValue([]);

        fetch.mockResolvedValue({
            ok: true,
            json,
        });

        await getChecklists(42);

        expect(json).toHaveBeenCalledOnce();
    });

    it("выбрасывает ошибку при неудачном HTTP-ответе", async () => {
        fetch.mockResolvedValue({
            ok: false,
            status: 500,
        });

        await expect(getChecklists(42)).rejects.toThrow(
            "Не удалось загрузить чек-листы"
        );
    });

    it("не вызывает response.json при HTTP-ошибке", async () => {
        const json = vi.fn();

        fetch.mockResolvedValue({
            ok: false,
            status: 500,
            json,
        });

        await expect(getChecklists(42)).rejects.toThrow();

        expect(json).not.toHaveBeenCalled();
    });

    it("передаёт ошибку при сетевом сбое", async () => {
        fetch.mockRejectedValue(new Error("Network Error"));

        await expect(getChecklists(42)).rejects.toThrow(
            "Network Error"
        );
    });
});

describe("setStepCompleted", () => {
    beforeEach(() => {
        vi.stubGlobal("fetch", vi.fn());
    });

    afterEach(() => {
        vi.unstubAllGlobals();
    });

    it("отправляет PATCH-запрос на нужный endpoint", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ success: true }),
        });

        await setStepCompleted(42, 101, true);

        const [url, options] = fetch.mock.calls[0];

        expect(url.pathname).toBe("/checklists/steps/101");
        expect(url.port).toBe("8000");
        expect(options.method).toBe("PATCH");
    });

    it("передаёт user_id в query-параметрах", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ success: true }),
        });

        await setStepCompleted(42, 101, true);

        const [url] = fetch.mock.calls[0];

        expect(url.searchParams.get("user_id")).toBe("42");
    });

    it("передаёт completed в JSON-теле запроса", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ success: true }),
        });

        await setStepCompleted(42, 101, true);

        const [, options] = fetch.mock.calls[0];

        expect(options.body).toBe(
            JSON.stringify({ completed: true })
        );
    });

    it("передаёт false при отмене выполнения шага", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ success: true }),
        });

        await setStepCompleted(42, 101, false);

        const [, options] = fetch.mock.calls[0];

        expect(JSON.parse(options.body)).toEqual({
            completed: false,
        });
    });

    it("устанавливает Content-Type application/json", async () => {
        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue({ success: true }),
        });

        await setStepCompleted(42, 101, true);

        const [, options] = fetch.mock.calls[0];

        expect(options.headers).toEqual({
            "Content-Type": "application/json",
        });
    });

    it("возвращает данные ответа сервера", async () => {
        const resultData = { success: true };

        fetch.mockResolvedValue({
            ok: true,
            json: vi.fn().mockResolvedValue(resultData),
        });

        const result = await setStepCompleted(42, 101, true);

        expect(result).toEqual(resultData);
    });

    it("выбрасывает ошибку при неудачном HTTP-ответе", async () => {
        fetch.mockResolvedValue({
            ok: false,
            status: 500,
        });

        await expect(
            setStepCompleted(42, 101, true)
        ).rejects.toThrow(
            "Не удалось сохранить выполнение шага"
        );
    });

    it("не вызывает response.json при HTTP-ошибке", async () => {
        const json = vi.fn();

        fetch.mockResolvedValue({
            ok: false,
            status: 500,
            json,
        });

        await expect(
            setStepCompleted(42, 101, true)
        ).rejects.toThrow();

        expect(json).not.toHaveBeenCalled();
    });

    it("передаёт ошибку при сетевом сбое", async () => {
        fetch.mockRejectedValue(new Error("Network Error"));

        await expect(
            setStepCompleted(42, 101, true)
        ).rejects.toThrow("Network Error");
    });
});
