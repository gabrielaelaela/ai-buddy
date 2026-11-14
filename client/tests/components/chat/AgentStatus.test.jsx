
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

import AgentStatus from "../../../src/components/chat/AgentStatus";

describe("AgentStatus", () => {
    it("отображает сообщение о генерации ответа", () => {
        render(<AgentStatus />);

        expect(screen.getByText("AI-buddy печатает")).toBeInTheDocument();
    });

    it("отображает аватар AI", () => {
        render(<AgentStatus />);

        const avatar = screen.getByAltText("AI");

        expect(avatar).toBeInTheDocument();
        expect(avatar).toHaveAttribute("src", "bot-icon.svg");
    });

    it("использует классы сообщения ассистента", () => {
        const { container } = render(<AgentStatus />);

        expect(
            container.querySelector(".message.message-assistant")
        ).toBeInTheDocument();

        expect(
            container.querySelector(".message-content.agent-status")
        ).toBeInTheDocument();
    });

    it("отображает три анимированные точки", () => {
        const { container } = render(<AgentStatus />);

        const dots = container.querySelectorAll(".animate-dots > span");

        expect(dots).toHaveLength(3);
        dots.forEach((dot) => {
            expect(dot).toHaveTextContent(".");
        });
    });

    it("отображает точки внутри блока анимации", () => {
        const { container } = render(<AgentStatus />);

        const dotsContainer = container.querySelector(".animate-dots");

        expect(dotsContainer).toBeInTheDocument();
        expect(dotsContainer).toHaveTextContent("...");
    });
});
