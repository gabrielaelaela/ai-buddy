
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import Authorization from "../../../src/components/authorization/Authorization"

describe("Authorization", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("показывает загрузку пользователей", () => {
    fetch.mockReturnValue(new Promise(() => {}));

    render(<Authorization onSelectUser={vi.fn()} />);

    expect(
      screen.getByText("Загружаем пользователей...")
    ).toBeInTheDocument();
  });

  it("отображает список пользователей после загрузки", async () => {
    fetch.mockResolvedValue({
      ok: true,
      json: async () => [
        {
          user_id: 1,
          name: "Иван Иванов",
          role: "Стажёр",
        },
        {
          user_id: 2,
          name: "Анна Петрова",
          role: "Куратор",
        },
      ],
    });

    render(<Authorization onSelectUser={vi.fn()} />);

    expect(await screen.findByText("Иван Иванов")).toBeInTheDocument();
    expect(screen.getByText("Анна Петрова")).toBeInTheDocument();
    expect(screen.getByText("Стажёр")).toBeInTheDocument();
    expect(screen.getByText("Куратор")).toBeInTheDocument();
  });

  it("показывает сообщение, если пользователей нет", async () => {
    fetch.mockResolvedValue({
      ok: true,
      json: async () => [],
    });

    render(<Authorization onSelectUser={vi.fn()} />);

    expect(
      await screen.findByText("Пользователи не найдены")
    ).toBeInTheDocument();
  });

  it("показывает ошибку при неуспешном HTTP-ответе", async () => {
    fetch.mockResolvedValue({
      ok: false,
    });

    vi.spyOn(console, "error").mockImplementation(() => {});

    render(<Authorization onSelectUser={vi.fn()} />);

    expect(
      await screen.findByText(
        "Не удалось загрузить список пользователей"
      )
    ).toBeInTheDocument();
  });

  it("показывает ошибку при сетевой ошибке", async () => {
    fetch.mockRejectedValue(new Error("Network error"));

    vi.spyOn(console, "error").mockImplementation(() => {});

    render(<Authorization onSelectUser={vi.fn()} />);

    expect(
      await screen.findByText(
        "Не удалось загрузить список пользователей"
      )
    ).toBeInTheDocument();
  });

  it("вызывает onSelectUser при выборе пользователя", async () => {
    const onSelectUser = vi.fn();

    const user = {
      user_id: 1,
      name: "Иван Иванов",
      role: "Стажёр",
    };

    fetch.mockResolvedValue({
      ok: true,
      json: async () => [user],
    });

    render(<Authorization onSelectUser={onSelectUser} />);

    const userName = await screen.findByText("Иван Иванов");
    fireEvent.click(userName.closest("button"));

    expect(onSelectUser).toHaveBeenCalledTimes(1);
    expect(onSelectUser).toHaveBeenCalledWith(user);
  });

  it("формирует инициалы пользователя", async () => {
    fetch.mockResolvedValue({
      ok: true,
      json: async () => [
        {
          user_id: 1,
          name: "Иван Иванов",
          role: "Стажёр",
        },
      ],
    });

    render(<Authorization onSelectUser={vi.fn()} />);

    expect(await screen.findByText("ИИ")).toBeInTheDocument();
  });
});
