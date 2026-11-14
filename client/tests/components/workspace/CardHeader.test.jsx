
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import CardHeader from "../../../src/components/workspace/CardHeader";

describe("CardHeader", () => {
    const defaultChecklist = {
        title: "Адаптация",
        icon: "/checklist.svg",
        percent: 75,
    };

    const defaultProps = {
        checklist: defaultChecklist,
        nameid: "checklist-1",
        onClick: vi.fn(),
        selected: null,
    };

    it("отображает название чек-листа", () => {
        render(<CardHeader {...defaultProps} />);

        expect(
            screen.getByRole("heading", { name: "Адаптация" })
        ).toBeInTheDocument();
    });

    it("отображает иконку чек-листа", () => {
        render(<CardHeader {...defaultProps} />);

        expect(screen.getByRole("img")).toHaveAttribute(
            "src",
            "/checklist.svg"
        );
    });

    it("отображает процент выполнения", () => {
        render(<CardHeader {...defaultProps} />);

        expect(screen.getByText("75%")).toBeInTheDocument();
    });

    it("устанавливает ширину прогресс-бара согласно проценту", () => {
        const { container } = render(<CardHeader {...defaultProps} />);

        const progressFill = container.querySelector(".progress-fill");

        expect(progressFill).toHaveStyle({ width: "75%" });
    });

    it("добавляет класс активной карточке", () => {
        const { container } = render(
            <CardHeader {...defaultProps} selected="checklist-1" />
        );

        expect(
            container.querySelector(".workspace-card")
        ).toHaveClass("workspace-card-active");
    });

    it("не добавляет класс активной карточке, если она не выбрана", () => {
        const { container } = render(
            <CardHeader {...defaultProps} selected="checklist-2" />
        );

        expect(
            container.querySelector(".workspace-card")
        ).not.toHaveClass("workspace-card-active");
    });

    it("вызывает onClick с nameid при нажатии на карточку", () => {
        const onClick = vi.fn();

        const { container } = render(
            <CardHeader {...defaultProps} onClick={onClick} />
        );

        fireEvent.click(container.querySelector(".workspace-card"));

        expect(onClick).toHaveBeenCalledOnce();
        expect(onClick).toHaveBeenCalledWith("checklist-1");
    });

    it("отображает карточку с нулевым прогрессом", () => {
        const { container } = render(
            <CardHeader
                {...defaultProps}
                checklist={{ ...defaultChecklist, percent: 0 }}
            />
        );

        expect(screen.getByText("0%")).toBeInTheDocument();
        expect(
            container.querySelector(".progress-fill")
        ).toHaveStyle({ width: "0%" });
    });

    it("отображает карточку со стопроцентным прогрессом", () => {
        const { container } = render(
            <CardHeader
                {...defaultProps}
                checklist={{ ...defaultChecklist, percent: 100 }}
            />
        );

        expect(screen.getByText("100%")).toBeInTheDocument();
        expect(
            container.querySelector(".progress-fill")
        ).toHaveStyle({ width: "100%" });
    });
});
