
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CuratorDashboard from " ../../../src/components/curator/CuratorDashboard";

const curator = {
  user_id: 10,
  name: "Мария Иванова",
};

const dashboardData = {
  trainees: [
    {
      user_id: 1,
      name: "Анна Смирнова",
      position: "Backend-разработчик",
      team: "Платформа",
      progress: 50,
      completed_steps: 5,
      total_steps: 10,
      checklists: [
        {
          id: 1,
          title: "Первый рабочий день",
          percent: 100,
          completed: 4,
          total: 4,
        },
        {
          id: 2,
          title: "Знакомство с командой",
          percent: 50,
          completed: 2,
          total: 4,
        },
      ],
    },
    {
      user_id: 2,
      name: "Иван Петров",
      position: "Frontend-разработчик",
      team: "Веб-разработка",
      progress: 100,
      completed_steps: 10,
      total_steps: 10,
      checklists: [],
    },
  ],
  time_off_requests: [
    {
      request_id: "REQ-1",
      employee_name: "Анна Смирнова",
      date: "2026-12-10",
      status: "pending",
    },
    {
      request_id: "REQ-2",
      employee_name: "Иван Петров",
      date: "2026-12-15",
      status: "approved",
    },
    {
      request_id: "REQ-3",
      employee_name: "Анна Смирнова",
      date: "2026-12-20",
      status: "rejected",
    },
    {
      request_id: "REQ-4",
      employee_name: "Иван Петров",
      date: "2026-12-25",
      status: "cancelled",
    },
  ],
};

function mockFetch(data = dashboardData, options = {}) {
  global.fetch = vi.fn().mockResolvedValue({
    ok: true,
    json: vi.fn().mockResolvedValue(data),
    ...options,
  });
}

async function renderDashboard(data = dashboardData) {
  mockFetch(data);

  render(<CuratorDashboard curator={curator} />);

  await screen.findByRole("heading", { name: "Панель куратора" });
}

describe("CuratorDashboard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("показывает загрузку при первом открытии панели", () => {
    global.fetch = vi.fn(() => new Promise(() => {}));

    render(<CuratorDashboard curator={curator} />);

    expect(
      screen.getByText("Загружаем панель куратора…")
    ).toBeInTheDocument();
  });

  it("запрашивает данные панели с ID текущего куратора", async () => {
    await renderDashboard();

    expect(global.fetch).toHaveBeenCalledTimes(1);

    const [url, options] = global.fetch.mock.calls[0];
    const parsedUrl = new URL(url);

    expect(parsedUrl.pathname).toBe("/api/curator/dashboard");
    expect(parsedUrl.searchParams.get("curator_id")).toBe("10");
    expect(options.signal).toBeInstanceOf(AbortSignal);
  });

  it("отображает заголовок и статистику панели", async () => {
    await renderDashboard();

    expect(screen.getByText("Панель куратора")).toBeInTheDocument();
    expect(screen.getByText("Следи за адаптацией стажёров и помогай им двигаться вперёд")).toBeInTheDocument();

    expect(screen.getByText("Средний прогресс")).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();

    expect(screen.getByText("Заявки на отгул")).toBeInTheDocument();
    expect(screen.getByText("закреплены за тобой")).toBeInTheDocument();
    expect(screen.getByText("ожидают решения руководителя")).toBeInTheDocument();
  });

  it("отображает список стажёров", async () => {
    await renderDashboard();

    const traineeList = document.querySelector(".curator-trainee-list");

    expect(within(traineeList).getByText("Анна Смирнова")).toBeInTheDocument();
    expect(within(traineeList).getByText("Иван Петров")).toBeInTheDocument();

    expect(
        within(traineeList).getByText("Backend-разработчик")
    ).toBeInTheDocument();

    expect(
        within(traineeList).getByText("Frontend-разработчик")
    ).toBeInTheDocument();
  });

  it("выбирает первого стажёра после загрузки данных", async () => {
    await renderDashboard();

    expect(
      screen.getByRole("heading", { name: "Анна Смирнова" })
    ).toBeInTheDocument();

    expect(
        document.querySelector(".curator-progress-summary")
    ).toHaveTextContent("Выполнено 5 из 10 задач");
  });

  it("отображает чек-листы выбранного стажёра", async () => {
    await renderDashboard();

    expect(screen.getByText("Чек-листы")).toBeInTheDocument();
    expect(screen.getByText("Первый рабочий день")).toBeInTheDocument();
    expect(screen.getByText("Знакомство с командой")).toBeInTheDocument();

    expect(screen.getByText("4 из 4 задач выполнено")).toBeInTheDocument();
    expect(screen.getByText("2 из 4 задач выполнено")).toBeInTheDocument();
  });

  it("переключает выбранного стажёра", async () => {
    await renderDashboard();

    fireEvent.click(screen.getByRole("button", { name: /Иван Петров/ }));

    expect(
      screen.getByRole("heading", { name: "Иван Петров" })
    ).toBeInTheDocument();

    expect(
        document.querySelector(".curator-progress-summary")
    ).toHaveTextContent("Выполнено 10 из 10 задач");

    expect(
      screen.getByText("Стажёру пока не назначены чек-листы")
    ).toBeInTheDocument();
  });

  it("позволяет искать стажёров по имени", async () => {
    await renderDashboard();

    fireEvent.change(
      screen.getByPlaceholderText("Поиск по имени или команде"),
      { target: { value: "Анна" } }
    );

    const traineeList = document.querySelector(".curator-trainee-list");

    expect(within(traineeList).getByText("Анна Смирнова")).toBeInTheDocument();
    expect(within(traineeList).queryByText("Иван Петров")).not.toBeInTheDocument();
  });

  it("позволяет искать стажёров по команде", async () => {
    await renderDashboard();

    fireEvent.change(
      screen.getByPlaceholderText("Поиск по имени или команде"),
      { target: { value: "Веб-разработка" } }
    );

    const traineeList = document.querySelector(".curator-trainee-list");

    expect(within(traineeList).getByText("Иван Петров")).toBeInTheDocument();
    expect(within(traineeList).queryByText("Анна Смирнова")).not.toBeInTheDocument();
  });

  it("показывает сообщение, если поиск не дал результатов", async () => {
    await renderDashboard();

    fireEvent.change(
      screen.getByPlaceholderText("Поиск по имени или команде"),
      { target: { value: "Несуществующий стажёр" } }
    );

    expect(
      screen.getByText("По этому фильтру никого нет")
    ).toBeInTheDocument();
  });

  it("фильтрует стажёров, которые ещё проходят адаптацию", async () => {
    await renderDashboard();

    fireEvent.click(screen.getByRole("button", { name: "В процессе" }));

    const traineeList = document.querySelector(".curator-trainee-list");

    expect(within(traineeList).getByText("Анна Смирнова")).toBeInTheDocument();
    expect(within(traineeList).queryByText("Иван Петров")).not.toBeInTheDocument();
  });

  it("фильтрует стажёров, завершивших адаптацию", async () => {
    await renderDashboard();

    fireEvent.click(screen.getByRole("button", { name: "Завершили" }));

    const traineeList = document.querySelector(".curator-trainee-list");

    expect(within(traineeList).getByText("Иван Петров")).toBeInTheDocument();
    expect(within(traineeList).queryByText("Анна Смирнова")).not.toBeInTheDocument();
  });

  it("возвращает всех стажёров при выборе фильтра Все", async () => {
    await renderDashboard();

    fireEvent.click(screen.getByRole("button", { name: "Завершили" }));
    fireEvent.click(screen.getByRole("button", { name: "Все" }));

    expect(screen.getAllByText("Анна Смирнова").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Иван Петров").length).toBeGreaterThan(0);
  });

  it("показывает прогресс адаптации в виде полосы", async () => {
    await renderDashboard();

    const progressBars = document.querySelectorAll(".curator-progress-fill");

    expect(progressBars.length).toBeGreaterThan(0);
    expect(progressBars[0]).toHaveStyle({ width: "75%" });
  });

  it("отображает заявки на отгулы", async () => {
    await renderDashboard();

    expect(screen.getByRole("heading", { name: "Заявки на отгулы" })).toBeInTheDocument();

    const requests = document.querySelector(".curator-request-list");

    expect(within(requests).getAllByText("Анна Смирнова")).toHaveLength(2);

    expect(screen.getByText("Одобрена")).toBeInTheDocument();
    expect(screen.getByText("Отклонена")).toBeInTheDocument();
    expect(screen.getByText("Отменена")).toBeInTheDocument();
    expect(screen.getByText("Ожидает подтверждения")).toBeInTheDocument();
  });

  it("считает только ожидающие заявки", async () => {
    await renderDashboard();

    const badges = document.querySelectorAll(".curator-badge");

    expect(badges).toHaveLength(1);
    expect(badges[0]).toHaveTextContent("1 новых");
  });

  it("отображает пустое состояние, если заявок нет", async () => {
    await renderDashboard({
      ...dashboardData,
      time_off_requests: [],
    });

    expect(screen.getByText("Пока нет заявок")).toBeInTheDocument();
    expect(
      screen.getByText(/Когда стажёры отправят запрос на отгул/)
    ).toBeInTheDocument();
  });

  it("отображает предупреждение об ошибке загрузки заявок", async () => {
    await renderDashboard({
      ...dashboardData,
      time_off_error: "Не удалось загрузить заявки",
    });

    expect(
      screen.getByText("Не удалось загрузить заявки")
    ).toBeInTheDocument();
  });

  it("показывает пустое состояние, если стажёров нет", async () => {
    await renderDashboard({
      trainees: [],
      time_off_requests: [],
    });

    expect(
      screen.getByText("Пока нет назначенных стажёров")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Выбери стажёра, чтобы посмотреть его прогресс")
    ).toBeInTheDocument();

    expect(screen.getByText("0%")).toBeInTheDocument();
  });

  it("показывает сообщение при ошибке первоначальной загрузки", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
    });

    render(<CuratorDashboard curator={curator} />);

    expect(
      await screen.findByText("Не удалось открыть панель")
    ).toBeInTheDocument();

    expect(
      screen.getByText("Не удалось загрузить панель куратора")
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Повторить" })
    ).toBeInTheDocument();
  });

  it("повторяет загрузку после первоначальной ошибки", async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValueOnce({ ok: false })
      .mockResolvedValueOnce({
        ok: true,
        json: vi.fn().mockResolvedValue(dashboardData),
      });

    render(<CuratorDashboard curator={curator} />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Повторить" })
    );

    expect(
      await screen.findByRole("heading", { name: "Панель куратора" })
    ).toBeInTheDocument();

    expect(global.fetch).toHaveBeenCalledTimes(2);
  });

  it("обновляет данные по кнопке Обновить", async () => {
    const updatedData = {
      ...dashboardData,
      trainees: [
        {
          ...dashboardData.trainees[0],
          progress: 80,
        },
      ],
    };

    global.fetch = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: vi.fn().mockResolvedValue(dashboardData),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: vi.fn().mockResolvedValue(updatedData),
      });

    render(<CuratorDashboard curator={curator} />);

    await screen.findByRole("heading", { name: "Панель куратора" });

    fireEvent.click(
      screen.getByRole("button", { name: /Обновить/ })
    );

    await waitFor(() => {
        expect(
            document.querySelector(
            ".curator-trainee-row .curator-percent"
            )
        ).toHaveTextContent("80%");
        });

    expect(global.fetch).toHaveBeenCalledTimes(2);
  });

  it("сохраняет выбранного стажёра после обновления данных, если он остался в списке", async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: vi.fn().mockResolvedValue(dashboardData),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: vi.fn().mockResolvedValue(dashboardData),
      });

    render(<CuratorDashboard curator={curator} />);

    await screen.findByRole("heading", { name: "Панель куратора" });

    fireEvent.click(screen.getByRole("button", { name: /Иван Петров/ }));

    fireEvent.click(screen.getByRole("button", { name: /Обновить/ }));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Иван Петров" })
      ).toBeInTheDocument();
    });
  });

  it("показывает inline-ошибку, если обновление завершилось ошибкой", async () => {
    global.fetch = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: vi.fn().mockResolvedValue(dashboardData),
      })
      .mockResolvedValueOnce({
        ok: false,
      });

    render(<CuratorDashboard curator={curator} />);

    await screen.findByRole("heading", { name: "Панель куратора" });

    fireEvent.click(screen.getByRole("button", { name: /Обновить/ }));

    await waitFor(() => {
      expect(
        screen.getByText("Не удалось загрузить панель куратора")
      ).toBeInTheDocument();
    });

    expect(
        screen.getAllByText("Анна Смирнова").length
    ).toBeGreaterThan(0);
  });

  it("не показывает ошибку при отмене запроса", async () => {
    let rejectFetch;

    global.fetch = vi.fn(
      () =>
        new Promise((resolve, reject) => {
          rejectFetch = reject;
        })
    );

    const { unmount } = render(
      <CuratorDashboard curator={curator} />
    );

    unmount();

    rejectFetch(
      Object.assign(new Error("Запрос отменён"), {
        name: "AbortError",
      })
    );

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledTimes(1);
    });
  });
});
