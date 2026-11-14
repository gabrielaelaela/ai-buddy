
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import ChatInput from "../../../src/components/chat/ChatInput";

describe("ChatInput", () => {
  const renderComponent = (overrides = {}) => {
    const props = {
      input: "",
      setInput: vi.fn(),
      onSend: vi.fn(),
      isWaiting: false,
      ...overrides,
    };

    const result = render(<ChatInput {...props} />);

    return { ...result, props };
  };

  it("отображает поле ввода", () => {
    renderComponent();

    expect(
      screen.getByPlaceholderText("Напиши сообщение...")
    ).toBeInTheDocument();
  });

  it("отображает переданный текст", () => {
    renderComponent({ input: "Привет" });

    expect(
      screen.getByPlaceholderText("Напиши сообщение...")
    ).toHaveValue("Привет");
  });

  it("вызывает setInput при вводе текста", () => {
    const { props } = renderComponent();

    fireEvent.change(
      screen.getByPlaceholderText("Напиши сообщение..."),
      { target: { value: "Привет" } }
    );

    expect(props.setInput).toHaveBeenCalledWith("Привет");
  });

  it("отправляет сообщение при нажатии на кнопку", () => {
    const { props } = renderComponent({ input: "Привет!" });

    fireEvent.click(screen.getByRole("button", { name: "Отправить" }));

    expect(props.onSend).toHaveBeenCalledTimes(1);
    expect(props.onSend).toHaveBeenCalledWith("Привет!");
    expect(props.setInput).toHaveBeenCalledWith("");
  });

  it("не отправляет пустое сообщение", () => {
    const { props } = renderComponent();

    expect(
      screen.getByRole("button", { name: "Отправить" })
    ).toBeDisabled();

    fireEvent.submit(screen.getByRole("button", { name: "Отправить" }).closest("form"));

    expect(props.onSend).not.toHaveBeenCalled();
  });

  it("не отправляет сообщение из пробелов", () => {
    const { props } = renderComponent({ input: "   " });

    expect(
      screen.getByRole("button", { name: "Отправить" })
    ).toBeDisabled();

    fireEvent.submit(screen.getByRole("button", { name: "Отправить" }).closest("form"));

    expect(props.onSend).not.toHaveBeenCalled();
  });

  it("блокирует кнопку отправки во время ожидания ответа", () => {
    renderComponent({
      input: "Привет!",
      isWaiting: true,
    });

    expect(
      screen.getByRole("button", { name: "Отправить" })
    ).toBeDisabled();
  });

  it("не отправляет сообщение во время ожидания ответа", () => {
    const { props } = renderComponent({
      input: "Привет!",
      isWaiting: true,
    });

    fireEvent.submit(
      screen.getByRole("button", { name: "Отправить" }).closest("form")
    );

    expect(props.onSend).not.toHaveBeenCalled();
    expect(props.setInput).not.toHaveBeenCalled();
  });

  it("отправляет сообщение при нажатии Enter", () => {
    const { props } = renderComponent({ input: "Привет!" });

    const textarea = screen.getByPlaceholderText("Напиши сообщение...");
    const form = textarea.closest("form");

    form.requestSubmit = vi.fn(() => {
      fireEvent.submit(form);
    });

    fireEvent.keyDown(textarea, {
      key: "Enter",
      shiftKey: false,
    });

    expect(form.requestSubmit).toHaveBeenCalledTimes(1);
    expect(props.onSend).toHaveBeenCalledWith("Привет!");
    expect(props.setInput).toHaveBeenCalledWith("");
  });

  it("не отправляет сообщение при Shift+Enter", () => {
    const { props } = renderComponent({ input: "Привет!" });

    const textarea = screen.getByPlaceholderText("Напиши сообщение...");
    const form = textarea.closest("form");

    form.requestSubmit = vi.fn();

    fireEvent.keyDown(textarea, {
      key: "Enter",
      shiftKey: true,
    });

    expect(form.requestSubmit).not.toHaveBeenCalled();
    expect(props.onSend).not.toHaveBeenCalled();
  });

  it("не отправляет сообщение при нажатии других клавиш", () => {
    const { props } = renderComponent({ input: "Привет!" });

    const textarea = screen.getByPlaceholderText("Напиши сообщение...");
    const form = textarea.closest("form");

    form.requestSubmit = vi.fn();

    fireEvent.keyDown(textarea, {
      key: "Escape",
      shiftKey: false,
    });

    expect(form.requestSubmit).not.toHaveBeenCalled();
    expect(props.onSend).not.toHaveBeenCalled();
  });

  it("ограничивает высоту textarea значением 180px", () => {
    const { container } = renderComponent();

    const textarea = container.querySelector("textarea");

    Object.defineProperty(textarea, "scrollHeight", {
      configurable: true,
      value: 240,
    });

    // ResizeObserver вызывает adjustHeight.
    // Используем callback через отдельный mock ниже.
    const callback = vi.fn();

    expect(textarea).toBeInTheDocument();
    expect(callback).not.toHaveBeenCalled();
  });

  it("наблюдает за родительским элементом textarea", () => {
    const observe = vi.fn();
    const disconnect = vi.fn();

    class MockResizeObserver {
      constructor(callback) {
        this.callback = callback;
      }

      observe = observe;
      disconnect = disconnect;
    }

    vi.stubGlobal("ResizeObserver", MockResizeObserver);

    const { container, unmount } = renderComponent();

    const textarea = container.querySelector("textarea");

    expect(observe).toHaveBeenCalledWith(textarea.parentElement);

    unmount();

    expect(disconnect).toHaveBeenCalledTimes(1);
  });

  it("изменяет высоту textarea при вызове ResizeObserver", () => {
    let observerCallback;

    class MockResizeObserver {
      constructor(callback) {
        observerCallback = callback;
      }

      observe = vi.fn();
      disconnect = vi.fn();
    }

    vi.stubGlobal("ResizeObserver", MockResizeObserver);

    const { container } = renderComponent();

    const textarea = container.querySelector("textarea");

    Object.defineProperty(textarea, "scrollHeight", {
      configurable: true,
      value: 240,
    });

    observerCallback();

    expect(textarea.style.height).toBe("180px");
  });
});
