
import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

import Sidebar from "../../../src/components/sidebar/Sidebar";

describe("Sidebar", () => {
    it("отображает заголовок Sidebar", () => {
        render(<Sidebar />);

        expect(
            screen.getByRole("heading", { name: "Sidebar" })
        ).toBeInTheDocument();
    });

    it("использует класс sidebar", () => {
        const { container } = render(<Sidebar />);

        expect(
            container.querySelector(".sidebar")
        ).toBeInTheDocument();
    });

    it("отображает заголовок внутри контейнера sidebar", () => {
        const { container } = render(<Sidebar />);

        const sidebar = container.querySelector(".sidebar");

        expect(sidebar).toContainElement(
            screen.getByRole("heading", { name: "Sidebar" })
        );
    });
});
