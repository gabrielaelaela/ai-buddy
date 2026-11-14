
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import Checklist from "../../../src/components/workspace/Checklist";

describe("Checklist", () => {
    const defaultChecklist = {
        title: "Адаптация",
        icon: "/checklist.svg",
        steps: [
            {
                id: 1,
                title: "Познакомиться с командой",
                status: "completed",
                deadline: "2026-11-15",
            },
            {
                id: 2,
                title: "Изучить документацию",
                status: "in_progress",
                deadline: "2026-11-20",
            },
            {
                id: 3,
                title: "Выполнить первое задание",
                status: "upcoming",
                deadline: null,
            },
        ],
    };

    const createProps = (overrides = {}) => ({
        checklist: defaultChecklist,
        isStepCompleted: (index) =>
            defaultChecklist.steps[index]?.status === "completed",
        toggleCompleted: vi.fn(),
        saving: false,
        ...overrides,
    });

    it("отображает название чек-листа", () => {
        render(<Checklist {...createProps()} />);

        expect(
            screen.getByRole("heading", { name: "Адаптация" })
        ).toBeInTheDocument();
    });

    it("отображает иконку чек-листа", () => {
        render(<Checklist {...createProps()} />);

        expect(screen.getByRole("img")).toHaveAttribute(
            "src",
            "/checklist.svg"
        );
    });

    it("отображает все шаги чек-листа", () => {
        render(<Checklist {...createProps()} />);

        expect(screen.getByText("Познакомиться с командой")).toBeInTheDocument();
        expect(screen.getByText("Изучить документацию")).toBeInTheDocument();
        expect(screen.getByText("Выполнить первое задание")).toBeInTheDocument();
    });

    it("отображает первый невыполненный шаг как текущий", () => {
        render(<Checklist {...createProps()} />);

        expect(
            screen.getByText("Текущий шаг: 2. Изучить документацию")
        ).toBeInTheDocument();
    });

    it("отображает дедлайн текущего шага", () => {
        const { container } = render(<Checklist {...createProps()} />);

        const deadline = container.querySelector(".current-step-deadline");

        expect(deadline).toBeInTheDocument();
        expect(deadline).toHaveTextContent("До 20.11.2026");
    });

    it("форматирует дедлайны остальных шагов", () => {
        render(<Checklist {...createProps()} />);

        expect(screen.getByText("До 15.11.2026")).toBeInTheDocument();
    });

    it("отображает сообщение, если все шаги выполнены", () => {
        const checklist = {
            ...defaultChecklist,
            steps: defaultChecklist.steps.map((step) => ({
                ...step,
                status: "completed",
            })),
        };

        render(
            <Checklist
                {...createProps({
                    checklist,
                    isStepCompleted: () => true,
                })}
            />
        );

        expect(screen.getByText("Все шаги выполнены")).toBeInTheDocument();
    });

    it("не отображает текущий дедлайн, если все шаги выполнены", () => {
        const checklist = {
            ...defaultChecklist,
            steps: defaultChecklist.steps.map((step) => ({
                ...step,
                status: "completed",
            })),
        };

        const { container } = render(
            <Checklist
                {...createProps({
                    checklist,
                    isStepCompleted: () => true,
                })}
            />
        );

        expect(
            container.querySelector(".current-step-deadline")
        ).not.toBeInTheDocument();
    });

    it("отмечает выполненный шаг соответствующим классом", () => {
        render(<Checklist {...createProps()} />);

        expect(
            screen.getByRole("checkbox", {
                name: "Познакомиться с командой",
            })
        ).toHaveClass("step-completed");
    });

    it("отмечает невыполненный шаг соответствующим классом", () => {
        render(<Checklist {...createProps()} />);

        expect(
            screen.getByRole("checkbox", {
                name: "Изучить документацию",
            })
        ).toHaveClass("step-upcoming");
    });

    it("устанавливает aria-checked для выполненного шага", () => {
        render(<Checklist {...createProps()} />);

        expect(
            screen.getByRole("checkbox", {
                name: "Познакомиться с командой",
            })
        ).toHaveAttribute("aria-checked", "true");
    });

    it("устанавливает aria-checked для невыполненного шага", () => {
        render(<Checklist {...createProps()} />);

        expect(
            screen.getByRole("checkbox", {
                name: "Изучить документацию",
            })
        ).toHaveAttribute("aria-checked", "false");
    });

    it("вызывает toggleCompleted при клике по шагу", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({ toggleCompleted })}
            />
        );

        fireEvent.click(
            screen.getByRole("checkbox", {
                name: "Изучить документацию",
            })
        );

        expect(toggleCompleted).toHaveBeenCalledOnce();
        expect(toggleCompleted).toHaveBeenCalledWith(1);
    });

    it("вызывает toggleCompleted при нажатии Enter", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({ toggleCompleted })}
            />
        );

        fireEvent.keyDown(
            screen.getByRole("checkbox", {
                name: "Изучить документацию",
            }),
            { key: "Enter" }
        );

        expect(toggleCompleted).toHaveBeenCalledOnce();
        expect(toggleCompleted).toHaveBeenCalledWith(1);
    });

    it("вызывает toggleCompleted при нажатии Space", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({ toggleCompleted })}
            />
        );

        fireEvent.keyDown(
            screen.getByRole("checkbox", {
                name: "Изучить документацию",
            }),
            { key: " " }
        );

        expect(toggleCompleted).toHaveBeenCalledOnce();
        expect(toggleCompleted).toHaveBeenCalledWith(1);
    });

    it("не вызывает toggleCompleted при нажатии другой клавиши", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({ toggleCompleted })}
            />
        );

        fireEvent.keyDown(
            screen.getByRole("checkbox", {
                name: "Изучить документацию",
            }),
            { key: "Escape" }
        );

        expect(toggleCompleted).not.toHaveBeenCalled();
    });

    it("не вызывает toggleCompleted при клике во время сохранения", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({
                    toggleCompleted,
                    saving: true,
                })}
            />
        );

        const step = screen.getByRole("checkbox", {
            name: "Изучить документацию",
        });

        fireEvent.click(step);

        expect(toggleCompleted).not.toHaveBeenCalled();
    });

    it("не вызывает toggleCompleted при нажатии Enter во время сохранения", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({
                    toggleCompleted,
                    saving: true,
                })}
            />
        );

        const step = screen.getByRole("checkbox", {
            name: "Изучить документацию",
        });

        fireEvent.keyDown(step, { key: "Enter" });

        expect(toggleCompleted).not.toHaveBeenCalled();
    });

    it("не вызывает toggleCompleted при нажатии Space во время сохранения", () => {
        const toggleCompleted = vi.fn();

        render(
            <Checklist
                {...createProps({
                    toggleCompleted,
                    saving: true,
                })}
            />
        );

        const step = screen.getByRole("checkbox", {
            name: "Изучить документацию",
        });

        fireEvent.keyDown(step, { key: " " });

        expect(toggleCompleted).not.toHaveBeenCalled();
    });

    it("устанавливает aria-disabled во время сохранения", () => {
        render(
            <Checklist
                {...createProps({ saving: true })}
            />
        );

        const steps = screen.getAllByRole("checkbox");

        steps.forEach((step) => {
            expect(step).toHaveAttribute("aria-disabled", "true");
        });
    });

    it("устанавливает tabIndex -1 во время сохранения", () => {
        render(
            <Checklist
                {...createProps({ saving: true })}
            />
        );

        const steps = screen.getAllByRole("checkbox");

        steps.forEach((step) => {
            expect(step).toHaveAttribute("tabindex", "-1");
        });
    });

    it("устанавливает tabIndex 0, когда сохранение не выполняется", () => {
        render(<Checklist {...createProps({ saving: false })} />);

        const steps = screen.getAllByRole("checkbox");

        steps.forEach((step) => {
            expect(step).toHaveAttribute("tabindex", "0");
        });
    });

    it("отображает чек-лист без шагов", () => {
        const checklist = {
            ...defaultChecklist,
            steps: [],
        };

        render(
            <Checklist
                {...createProps({
                    checklist,
                    isStepCompleted: () => false,
                })}
            />
        );

        expect(screen.getByText("Адаптация")).toBeInTheDocument();
        expect(screen.getByText("Все шаги выполнены")).toBeInTheDocument();
    });

    it("не отображает дедлайн, если он отсутствует", () => {
        const checklist = {
            ...defaultChecklist,
            steps: [
                {
                    id: 1,
                    title: "Первый шаг",
                    status: "in_progress",
                    deadline: null,
                },
            ],
        };

        const { container } = render(
            <Checklist
                {...createProps({
                    checklist,
                    isStepCompleted: () => false,
                })}
            />
        );

        expect(
            container.querySelector(".step-deadline")
        ).not.toBeInTheDocument();
    });
});
