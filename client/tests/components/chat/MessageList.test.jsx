
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import MessageList from "../../../src/components/chat/MessageList";

vi.mock("../../../src/components/chat/AgentStatus", () => ({
  default: () => <div data-testid="agent-status">AI печатает...</div>,
}));

describe("MessageList", () => {
  const renderComponent = (messages = [], isThinking = false) => {
    return render(
      <MessageList
        messages={messages}
        isThinking={isThinking}
      />
    );
  };

  it("показывает сообщение о загрузке, если список пуст", () => {
    renderComponent();

    expect(
      screen.getByText("Загрузка чата ...")
    ).toBeInTheDocument();
  });

  it("отображает пользовательское сообщение", () => {
    renderComponent([
      {
        id: 1,
        role: "user",
        text: "Привет!",
      },
    ]);

    expect(screen.getByText("Привет!")).toBeInTheDocument();
    expect(
      document.querySelector(".message-user")
    ).toBeInTheDocument();
  });

  it("отображает сообщение ассистента", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Здравствуйте!",
      },
    ]);

    expect(screen.getByText("Здравствуйте!")).toBeInTheDocument();
    expect(
      document.querySelector(".message-assistant")
    ).toBeInTheDocument();
  });

  it("отображает аватар ассистента", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Ответ",
      },
    ]);

    expect(screen.getByAltText("AI")).toBeInTheDocument();
  });

  it("не отображает аватар пользователя", () => {
    renderComponent([
      {
        id: 1,
        role: "user",
        text: "Привет",
      },
    ]);

    expect(screen.queryByAltText("AI")).not.toBeInTheDocument();
  });

  it("отображает несколько сообщений", () => {
    renderComponent([
      { id: 1, role: "user", text: "Первое сообщение" },
      { id: 2, role: "assistant", text: "Второе сообщение" },
      { id: 3, role: "user", text: "Третье сообщение" },
    ]);

    expect(screen.getByText("Первое сообщение")).toBeInTheDocument();
    expect(screen.getByText("Второе сообщение")).toBeInTheDocument();
    expect(screen.getByText("Третье сообщение")).toBeInTheDocument();

    expect(document.querySelectorAll(".message")).toHaveLength(3);
  });

  it("рендерит Markdown в сообщении ассистента", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "**Важный текст**",
      },
    ]);

    const strong = document.querySelector(".message-content strong");

    expect(strong).toBeInTheDocument();
    expect(strong).toHaveTextContent("Важный текст");
  });

  it("рендерит Markdown в пользовательском сообщении", () => {
    renderComponent([
      {
        id: 1,
        role: "user",
        text: "**Привет**",
      },
    ]);

    expect(document.querySelector(".message-content strong"))
      .toHaveTextContent("Привет");
  });

  it("удаляет раздел Источники из текста ассистента", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Основной ответ.\n\n## Источники\n- Ссылка 1\n- Ссылка 2",
      },
    ]);

    expect(screen.getByText("Основной ответ.")).toBeInTheDocument();
    expect(screen.queryByText("Ссылка 1")).not.toBeInTheDocument();
    expect(screen.queryByText("Ссылка 2")).not.toBeInTheDocument();
  });

  it.each([
    ["Источники", "## Источники\n- Ссылка"],
    ["Источники с двоеточием", "### Источники:\n- Ссылка"],
    ["Источники в нижнем регистре", "## источники\n- Ссылка"],
    ["Источники без пробела", "##Источники\n- Ссылка"],
  ])("удаляет раздел %s", (_, section) => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: `Ответ ассистента.\n\n${section}`,
      },
    ]);

    expect(screen.getByText("Ответ ассистента.")).toBeInTheDocument();
    expect(screen.queryByText("- Ссылка")).not.toBeInTheDocument();
  });

  it("не удаляет слово Источники из обычного текста", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Источники информации можно найти в интернете.",
      },
    ]);

    expect(
      screen.getByText("Источники информации можно найти в интернете.")
    ).toBeInTheDocument();
  });

  it("не удаляет раздел Источники из пользовательского сообщения", () => {
    renderComponent([
      {
        id: 1,
        role: "user",
        text: "Мои источники:\n\n## Источники\n- Ссылка",
      },
    ]);

    expect(screen.getByText("Мои источники:")).toBeInTheDocument();
    expect(screen.getByText("Ссылка")).toBeInTheDocument();
  });

  it("отображает источники с URL в виде ссылок", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Ответ",
        sources: [
          {
            source_type: "habr",
            title: "Статья на Habr",
            url: "https://habr.com/article",
          },
        ],
      },
    ]);

    const link = screen.getByRole("link", {
      name: "Статья на Habr",
    });

    expect(link).toHaveAttribute(
      "href",
      "https://habr.com/article"
    );
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute(
      "rel",
      "noopener noreferrer"
    );
  });

  it("отображает источник без URL обычным текстом", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Ответ",
        sources: [
          {
            source_type: "internal",
            title: "Внутренний документ",
            url: null,
          },
        ],
      },
    ]);

    expect(
      screen.getByText("Внутренний документ")
    ).toBeInTheDocument();

    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("отображает несколько источников", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Ответ",
        sources: [
          {
            source_type: "habr",
            title: "Статья 1",
            url: "https://example.com/1",
          },
          {
            source_type: "github",
            title: "Статья 2",
            url: "https://example.com/2",
          },
        ],
      },
    ]);

    expect(screen.getByText("Статья 1")).toBeInTheDocument();
    expect(screen.getByText("Статья 2")).toBeInTheDocument();
    expect(screen.getByText("Источники")).toBeInTheDocument();
  });

  it("не отображает блок источников, если массив пустой", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Ответ",
        sources: [],
      },
    ]);

    expect(
      document.querySelector(".message-sources")
    ).not.toBeInTheDocument();
  });

  it("не отображает блок источников, если sources отсутствует", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "Ответ",
      },
    ]);

    expect(
      document.querySelector(".message-sources")
    ).not.toBeInTheDocument();
  });

  it("отображает время сообщения", () => {
    const date = "2026-11-14T10:30:00.000Z";

    renderComponent([
      {
        id: 1,
        role: "user",
        text: "Привет",
        createdAt: date,
      },
    ]);

    const expectedTime = new Date(date).toLocaleTimeString(
      "ru-RU",
      {
        hour: "2-digit",
        minute: "2-digit",
      }
    );

    expect(
      document.querySelector(".message-time")
    ).toHaveTextContent(expectedTime);
  });

  it("не отображает время, если createdAt отсутствует", () => {
    renderComponent([
      {
        id: 1,
        role: "user",
        text: "Привет",
      },
    ]);

    expect(
      document.querySelector(".message-time")
    ).toBeEmptyDOMElement();
  });

  it("отображает индикатор генерации ответа", () => {
    renderComponent([], true);

    expect(
      screen.getByTestId("agent-status")
    ).toBeInTheDocument();
  });

  it("не отображает индикатор генерации, если isThinking false", () => {
    renderComponent([], false);

    expect(
      screen.queryByTestId("agent-status")
    ).not.toBeInTheDocument();
  });

  it("отображает индикатор генерации вместе с сообщениями", () => {
    renderComponent(
      [
        {
          id: 1,
          role: "user",
          text: "Привет",
        },
      ],
      true
    );

    expect(screen.getByText("Привет")).toBeInTheDocument();
    expect(screen.getByTestId("agent-status")).toBeInTheDocument();
  });

  it("обрабатывает пустой текст ассистента", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "",
      },
    ]);

    expect(
      document.querySelector(".message-assistant")
    ).toBeInTheDocument();
  });

  it("обрабатывает null в тексте пользовательского сообщения", () => {
    renderComponent([
      {
        id: 1,
        role: "user",
        text: null,
      },
    ]);

    expect(
      document.querySelector(".message-user")
    ).toBeInTheDocument();
  });

  it("отображает GFM-таблицы из Markdown", () => {
    renderComponent([
      {
        id: 1,
        role: "assistant",
        text: "| Имя | Роль |\n| --- | --- |\n| Иван | Стажёр |",
      },
    ]);

    expect(document.querySelector("table")).toBeInTheDocument();
    expect(screen.getByText("Иван")).toBeInTheDocument();
    expect(screen.getByText("Стажёр")).toBeInTheDocument();
  });
});
