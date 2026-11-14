
import {
    describe,
    it,
    expect,
    vi,
    beforeEach,
    afterEach,
} from "vitest";
import {
    render,
    screen,
    fireEvent,
    waitFor,
} from "@testing-library/react";

import Workspace from "../../../src/components/workspace/Workspace";
import {
    getChecklists,
    setStepCompleted,
} from "../../../src/services/checklists";

vi.mock("../../../src/services/checklists", () => ({
    getChecklists: vi.fn(),
    setStepCompleted: vi.fn(),
}));

vi.mock("../../../src/components/workspace/CardHeader.jsx", () => ({
    default: ({ checklist, nameid, onClick, selected }) => (
        <button
            data-testid={`card-${nameid}`}
            data-selected={selected === nameid ? "true" : "false"}
            onClick={() => onClick(nameid)}
        >
            {checklist.title}
        </button>
    ),
}));

vi.mock("../../../src/components/workspace/Checklist.jsx", () => ({
    default: ({ checklist, isStepCompleted, toggleCompleted, saving }) => (
        <div data-testid="checklist">
            <h4>{checklist.title}</h4>

            {checklist.steps.map((step, index) => (
                <button
                    key={step.id}
                    data-testid={`step-${step.id}`}
                    data-completed={isStepCompleted(index) ? "true" : "false"}
                    data-saving={saving ? "true" : "false"}
                    onClick={() => toggleCompleted(index)}
                >
                    {step.title}
                </button>
            ))}
        </div>
    ),
}));

describe("Workspace", () => {
    const userId = 42;

    const checklists = [
        {
            id: 1,
            title: "Адаптация",
            icon: "/checklist.svg",
            percent: 50,
            steps: [
                {
                    id: 101,
                    title: "Познакомиться с командой",
                    status: "in_progress",
                    deadline: null,
                },
                {
                    id: 102,
                    title: "Изучить документацию",
                    status: "completed",
                    deadline: null,
                },
            ],
        },
        {
            id: 2,
            title: "Обучение",
            icon: "/training.svg",
            percent: 0,
            steps: [
                {
                    id: 201,
                    title: "Пройти первый курс",
                    status: "upcoming",
                    deadline: null,
                },
            ],
        },
    ];

    beforeEach(() => {
        vi.clearAllMocks();
        getChecklists.mockResolvedValue(checklists);
        setStepCompleted.mockResolvedValue(undefined);
    });

    afterEach(() => {
        vi.restoreAllMocks();
    });

    it("отображает заголовок рабочего пространства", () => {
        render(<Workspace userId={userId} />);

        expect(
            screen.getByRole("heading", { name: "Мои чек-листы" })
        ).toBeInTheDocument();
    });

    it("загружает чек-листы при наличии userId", async () => {
        render(<Workspace userId={userId} />);

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalledWith(
                userId,
                expect.any(AbortSignal)
            );
        });
    });

    it("отображает состояние загрузки", () => {
        getChecklists.mockReturnValue(new Promise(() => {}));

        render(<Workspace userId={userId} />);

        expect(screen.getByRole("status")).toHaveTextContent(
            "Загрузка чек-листов…"
        );
    });

    it("отображает загруженные чек-листы", async () => {
        render(<Workspace userId={userId} />);

        expect(await screen.findByTestId("card-1")).toHaveTextContent("Адаптация");
        expect(screen.getByTestId("card-2")).toHaveTextContent("Обучение");
    });

    it("автоматически выбирает первый чек-лист", async () => {
        render(<Workspace userId={userId} />);

        const firstCard = await screen.findByTestId("card-1");
        const secondCard = screen.getByTestId("card-2");

        expect(firstCard).toHaveAttribute("data-selected", "true");
        expect(secondCard).toHaveAttribute("data-selected", "false");

        expect(screen.getByTestId("checklist")).toHaveTextContent("Адаптация");
    });

    it("переключает выбранный чек-лист при клике", async () => {
        render(<Workspace userId={userId} />);

        const secondCard = await screen.findByTestId("card-2");

        fireEvent.click(secondCard);

        expect(secondCard).toHaveAttribute("data-selected", "true");
        expect(screen.getByTestId("card-1")).toHaveAttribute(
            "data-selected",
            "false"
        );

        expect(screen.getByTestId("checklist")).toHaveTextContent("Обучение");
        expect(
            screen.getByText("Пройти первый курс")
        ).toBeInTheDocument();
    });

    it("отображает сообщение, если чек-листов нет", async () => {
        getChecklists.mockResolvedValue([]);

        render(<Workspace userId={userId} />);

        expect(
            await screen.findByText("Чек-листы пока не назначены")
        ).toBeInTheDocument();

        expect(screen.queryByTestId("checklist")).not.toBeInTheDocument();
    });

    it("отображает ошибку при неудачной загрузке", async () => {
        const error = new Error("Ошибка загрузки");

        getChecklists.mockRejectedValue(error);
        vi.spyOn(console, "error").mockImplementation(() => {});

        render(<Workspace userId={userId} />);

        expect(await screen.findByRole("alert")).toHaveTextContent(
            "Ошибка загрузки"
        );

        expect(console.error).toHaveBeenCalledWith(
            "Ошибка загрузки чек-листов:",
            error
        );

        expect(
            screen.queryByText("Чек-листы пока не назначены")
        ).not.toBeInTheDocument();
    });

    it("не загружает чек-листы без userId", () => {
        render(<Workspace userId={null} />);

        expect(getChecklists).not.toHaveBeenCalled();
    });

    it("отменяет запрос при размонтировании компонента", async () => {
        getChecklists.mockReturnValue(new Promise(() => {}));

        const { unmount } = render(<Workspace userId={userId} />);

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalled();
        });

        const signal = getChecklists.mock.calls[0][1];

        expect(signal).toBeInstanceOf(AbortSignal);
        expect(signal.aborted).toBe(false);

        unmount();

        expect(signal.aborted).toBe(true);
    });

    it("отменяет предыдущий запрос при смене userId", async () => {
        getChecklists.mockReturnValue(new Promise(() => {}));

        const { rerender } = render(<Workspace userId={userId} />);

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalledTimes(1);
        });

        const firstSignal = getChecklists.mock.calls[0][1];

        rerender(<Workspace userId={99} />);

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalledTimes(2);
        });

        const secondSignal = getChecklists.mock.calls[1][1];

        expect(firstSignal.aborted).toBe(true);
        expect(secondSignal.aborted).toBe(false);
        expect(getChecklists.mock.calls[1][0]).toBe(99);
    });

    it("игнорирует ошибку AbortError", async () => {
        const abortError = new Error("Aborted");
        abortError.name = "AbortError";

        getChecklists.mockRejectedValue(abortError);

        const consoleSpy = vi.spyOn(console, "error").mockImplementation(() => {});

        const { unmount } = render(<Workspace userId={userId} />);

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalled();
        });

        unmount();

        await waitFor(() => {
            expect(consoleSpy).not.toHaveBeenCalled();
        });
    });

    it("отмечает шаг выполненным и обновляет данные", async () => {
        const updatedChecklists = [
            {
                ...checklists[0],
                percent: 100,
                steps: checklists[0].steps.map((step) => ({
                    ...step,
                    status: "completed",
                })),
            },
            checklists[1],
        ];

        getChecklists
            .mockResolvedValueOnce(checklists)
            .mockResolvedValueOnce(updatedChecklists);

        render(<Workspace userId={userId} />);

        const step = await screen.findByTestId("step-101");

        expect(step).toHaveAttribute("data-completed", "false");

        fireEvent.click(step);

        await waitFor(() => {
            expect(setStepCompleted).toHaveBeenCalledWith(
                userId,
                101,
                true
            );
        });

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalledTimes(2);
        });

        await waitFor(() => {
            expect(screen.getByTestId("step-101")).toHaveAttribute(
                "data-completed",
                "true"
            );
        });
    });

    it("снимает отметку с ранее выполненного шага", async () => {
        const completedChecklists = [
            {
                ...checklists[0],
                steps: checklists[0].steps.map((step) => ({
                    ...step,
                    status: "completed",
                })),
            },
            checklists[1],
        ];

        getChecklists.mockResolvedValue(completedChecklists);

        render(<Workspace userId={userId} />);

        const step = await screen.findByTestId("step-101");

        expect(step).toHaveAttribute("data-completed", "true");

        fireEvent.click(step);

        await waitFor(() => {
            expect(setStepCompleted).toHaveBeenCalledWith(
                userId,
                101,
                false
            );
        });
    });

    it("повторно загружает чек-листы после успешного сохранения", async () => {
        render(<Workspace userId={userId} />);

        const step = await screen.findByTestId("step-101");

        fireEvent.click(step);

        await waitFor(() => {
            expect(getChecklists).toHaveBeenCalledTimes(2);
        });

        expect(getChecklists).toHaveBeenNthCalledWith(
            2,
            userId
        );
    });

    it("отображает ошибку при неудачном сохранении шага", async () => {
        const error = new Error("Не удалось сохранить шаг");

        setStepCompleted.mockRejectedValue(error);

        vi.spyOn(console, "error").mockImplementation(() => {});

        render(<Workspace userId={userId} />);

        const step = await screen.findByTestId("step-101");

        fireEvent.click(step);

        expect(await screen.findByRole("alert")).toHaveTextContent(
            "Не удалось сохранить шаг"
        );

        expect(getChecklists).toHaveBeenCalledTimes(1);
        expect(console.error).toHaveBeenCalledWith(
            "Ошибка обновления шага:",
            error
        );
    });

    it("не допускает повторное сохранение, пока первое выполняется", async () => {
        let resolveSaving;

        setStepCompleted.mockReturnValue(
            new Promise((resolve) => {
                resolveSaving = resolve;
            })
        );

        render(<Workspace userId={userId} />);

        const step = await screen.findByTestId("step-101");

        fireEvent.click(step);
        fireEvent.click(step);

        await waitFor(() => {
            expect(setStepCompleted).toHaveBeenCalledTimes(1);
        });

        expect(step).toHaveAttribute("data-saving", "true");

        resolveSaving();

        await waitFor(() => {
            expect(setStepCompleted).toHaveBeenCalledTimes(1);
            expect(screen.getByTestId("step-101")).toHaveAttribute(
                "data-saving",
                "false"
            );
        });
    });

    it("сбрасывает состояние сохранения после ошибки", async () => {
        setStepCompleted.mockRejectedValue(
            new Error("Ошибка сохранения")
        );

        vi.spyOn(console, "error").mockImplementation(() => {});

        render(<Workspace userId={userId} />);

        const step = await screen.findByTestId("step-101");

        fireEvent.click(step);

        await screen.findByRole("alert");

        await waitFor(() => {
            expect(screen.getByTestId("step-101")).toHaveAttribute(
                "data-saving",
                "false"
            );
        });
    });
});
