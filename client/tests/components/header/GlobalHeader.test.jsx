
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";

import Header from "../../../src/components/header/GlobalHeader";

describe("GlobalHeader", () => {
    const defaultEmployee = {
        name: "Иван Иванов",
        role: "Стажёр",
    };

    it("отображает название приложения", () => {
        render(<Header employee={defaultEmployee} onLogout={vi.fn()} />);

        expect(screen.getByText(/Авито Start/)).toBeInTheDocument();
        expect(screen.getByText(/AI-buddy/)).toBeInTheDocument();
    });

    it("отображает имя сотрудника", () => {
        render(<Header employee={defaultEmployee} onLogout={vi.fn()} />);

        expect(screen.getByText("Иван Иванов")).toBeInTheDocument();
    });

    it("отображает роль сотрудника", () => {
        render(<Header employee={defaultEmployee} onLogout={vi.fn()} />);

        expect(screen.getByText("Стажёр")).toBeInTheDocument();
    });

    it("формирует инициалы из двух слов имени", () => {
        render(<Header employee={defaultEmployee} onLogout={vi.fn()} />);

        expect(screen.getByText("ИИ")).toBeInTheDocument();
    });

    it("формирует инициалы из первого и второго слова длинного имени", () => {
        render(
            <Header
                employee={{
                    name: "Иван Петров Сидоров",
                    role: "Стажёр",
                }}
                onLogout={vi.fn()}
            />
        );

        expect(screen.getByText("ИП")).toBeInTheDocument();
    });

    it("формирует инициалы для имени из одного слова", () => {
        render(
            <Header
                employee={{ name: "Александр", role: "Стажёр" }}
                onLogout={vi.fn()}
            />
        );

        expect(screen.getByText("А")).toBeInTheDocument();
    });

    it("использует класс curator для куратора", () => {
        const { container } = render(
            <Header
                employee={{ name: "Анна Петрова", role: "Куратор" }}
                onLogout={vi.fn()}
            />
        );

        expect(
            container.querySelector(".profile-avatar.curator")
        ).toBeInTheDocument();
    });

    it("использует класс intern для стажёра", () => {
        const { container } = render(
            <Header employee={defaultEmployee} onLogout={vi.fn()} />
        );

        expect(
            container.querySelector(".profile-avatar.intern")
        ).toBeInTheDocument();
    });

    it("отображает состояние загрузки профиля", () => {
        render(<Header employee={null} onLogout={vi.fn()} />);

        expect(screen.getByText("Загрузка профиля…")).toBeInTheDocument();
        expect(screen.getByText("…")).toBeInTheDocument();
    });

    it("не отображает роль, если профиль не загружен", () => {
        const { container } = render(
            <Header employee={null} onLogout={vi.fn()} />
        );

        expect(container.querySelector(".profile-role")).toBeEmptyDOMElement();
    });

    it("вызывает onLogout при нажатии на кнопку выхода", () => {
        const onLogout = vi.fn();

        render(<Header employee={defaultEmployee} onLogout={onLogout} />);

        fireEvent.click(screen.getByRole("button", { name: "Выйти" }));

        expect(onLogout).toHaveBeenCalledOnce();
    });

    it("отображает логотип Авито", () => {
        const { container } = render(
            <Header employee={defaultEmployee} onLogout={vi.fn()} />
        );

        expect(
            container.querySelector('.header-title img')
        ).toHaveAttribute("src", "/avito.svg");
    });

    it("отображает иконку выхода", () => {
        render(<Header employee={defaultEmployee} onLogout={vi.fn()} />);

        const logoutButton = screen.getByRole("button", { name: "Выйти" });

        expect(logoutButton.querySelector("img")).toHaveAttribute(
            "src",
            "/logout.png"
        );
    });

    it("отображает заглушку, если employee не содержит name", () => {
        render(
            <Header employee={{ role: "Стажёр" }} onLogout={vi.fn()} />
        );

        expect(screen.getByText("…")).toBeInTheDocument();
        expect(screen.getByText("Стажёр")).toBeInTheDocument();
    });

    it("отображает заглушку, если имя пустое", () => {
        render(
            <Header
                employee={{ name: "", role: "Стажёр" }}
                onLogout={vi.fn()}
            />
        );

        expect(screen.getByText("…")).toBeInTheDocument();
    });

    it("отображает заглушку, если имя состоит из пробелов", () => {
        render(
            <Header
                employee={{ name: "   ", role: "Стажёр" }}
                onLogout={vi.fn()}
            />
        );

        expect(screen.getByText("…")).toBeInTheDocument();
    });

    it("отображает имя сотрудника, если оно есть", () => {
        render(
            <Header
                employee={{ name: "Анна Петрова", role: "Куратор" }}
                onLogout={vi.fn()}
            />
        );

        expect(screen.getByText("Анна Петрова")).toBeInTheDocument();
        expect(screen.getByText("АП")).toBeInTheDocument();
    });
});
