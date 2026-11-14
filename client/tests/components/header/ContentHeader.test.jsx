
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

import ContentHeader from "../../../src/components/header/ContentHeader";

describe("ContentHeader", () => {
    it("отображает приветствие с именем сотрудника", () => {
        render(<ContentHeader employee={{ name: "Александр Иванов" }} />);

        expect(screen.getByRole("heading", {
            name: "Привет, Александр!👋",
        })).toBeInTheDocument();
    });

    it("использует только первое слово имени", () => {
        render(<ContentHeader employee={{ name: "Анна Петрова Сидорова" }} />);

        expect(screen.getByText("Привет, Анна!👋")).toBeInTheDocument();
        expect(screen.queryByText(/Петрова/)).not.toBeInTheDocument();
    });

    it("обрабатывает отсутствие employee", () => {
        render(<ContentHeader />);

        expect(screen.getByText("Привет!👋")).toBeInTheDocument();
    });

    it("обрабатывает employee без name", () => {
        render(<ContentHeader employee={{}} />);

        expect(screen.getByText("Привет!👋")).toBeInTheDocument();
    });

    it("обрабатывает пустое имя", () => {
        render(<ContentHeader employee={{ name: "" }} />);

        expect(screen.getByText("Привет!👋")).toBeInTheDocument();
    });

    it("обрабатывает имя с несколькими пробелами", () => {
        render(<ContentHeader employee={{ name: "  Мария   Иванова  " }} />);

        expect(screen.getByText("Привет, Мария!👋")).toBeInTheDocument();
    });

    it("отображает подзаголовок", () => {
        render(<ContentHeader employee={{ name: "Мария" }} />);

        expect(
            screen.getByText("Твой путь адаптации в команде Авито")
        ).toBeInTheDocument();
    });

    it("использует класс content-header", () => {
        const { container } = render(<ContentHeader employee={{ name: "Мария" }} />);

        expect(
            container.querySelector("header.content-header")
        ).toBeInTheDocument();
    });
});
