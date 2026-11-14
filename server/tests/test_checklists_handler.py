
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import src.handlers.checklists as handler


@pytest.fixture
def client():
    """Создаёт тестовое FastAPI-приложение с роутером чек-листов."""
    app = FastAPI()
    app.include_router(handler.router)
    return TestClient(app)


def test_get_checklists_returns_data(client, monkeypatch):
    """Возвращает чек-листы пользователя."""
    expected = [
        {
            "id": "1",
            "title": "Адаптация",
            "steps": [],
            "total": 0,
            "completed": 0,
            "percent": 0,
        }
    ]

    get_checklists = AsyncMock(return_value=expected)
    monkeypatch.setattr(handler, "get_user_checklists", get_checklists)

    response = client.get("/checklists?user_id=5")

    assert response.status_code == 200
    assert response.json() == expected
    get_checklists.assert_awaited_once_with(user_id=5)


def test_get_checklists_returns_empty_list(client, monkeypatch):
    """Возвращает пустой список, если чек-листов нет."""
    get_checklists = AsyncMock(return_value=[])
    monkeypatch.setattr(handler, "get_user_checklists", get_checklists)

    response = client.get("/checklists?user_id=5")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("user_id", ["0", "-1"])
def test_get_checklists_rejects_invalid_user_id(
    client, monkeypatch, user_id
):
    """Отклоняет нулевой и отрицательный ID пользователя."""
    get_checklists = AsyncMock()
    monkeypatch.setattr(handler, "get_user_checklists", get_checklists)

    response = client.get(f"/checklists?user_id={user_id}")

    assert response.status_code == 422
    get_checklists.assert_not_awaited()


def test_get_checklists_requires_user_id(client, monkeypatch):
    """Требует обязательный параметр user_id."""
    get_checklists = AsyncMock()
    monkeypatch.setattr(handler, "get_user_checklists", get_checklists)

    response = client.get("/checklists")

    assert response.status_code == 422
    get_checklists.assert_not_awaited()


@pytest.mark.parametrize(
    ("completed", "expected_status"),
    [
        (True, "completed"),
        (False, "not_started"),
    ],
)
def test_set_step_completion_returns_result(
    client, monkeypatch, completed, expected_status
):
    """Изменяет статус шага и возвращает результат."""
    expected = {
        "id": "101",
        "status": expected_status,
    }

    set_completion = AsyncMock(return_value=expected)
    monkeypatch.setattr(
        handler,
        "set_user_step_completion",
        set_completion,
    )

    response = client.patch(
        "/checklists/steps/101?user_id=5",
        json={"completed": completed},
    )

    assert response.status_code == 200
    assert response.json() == expected

    set_completion.assert_awaited_once_with(
        user_id=5,
        step_id=101,
        completed=completed,
    )


def test_set_step_completion_returns_404_when_step_not_assigned(
    client, monkeypatch
):
    """Преобразует ошибку неназначенного шага в HTTP 404."""
    set_completion = AsyncMock(
        side_effect=handler.AssignedStepNotFoundError(
            "Assigned step not found"
        )
    )
    monkeypatch.setattr(
        handler,
        "set_user_step_completion",
        set_completion,
    )

    response = client.patch(
        "/checklists/steps/999?user_id=5",
        json={"completed": True},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Assigned step not found"
    }


@pytest.mark.parametrize("user_id", ["0", "-1"])
def test_set_step_completion_rejects_invalid_user_id(
    client, monkeypatch, user_id
):
    """Отклоняет нулевой и отрицательный ID пользователя."""
    set_completion = AsyncMock()
    monkeypatch.setattr(
        handler,
        "set_user_step_completion",
        set_completion,
    )

    response = client.patch(
        f"/checklists/steps/101?user_id={user_id}",
        json={"completed": True},
    )

    assert response.status_code == 422
    set_completion.assert_not_awaited()


def test_set_step_completion_requires_user_id(client, monkeypatch):
    """Требует user_id при изменении статуса."""
    set_completion = AsyncMock()
    monkeypatch.setattr(
        handler,
        "set_user_step_completion",
        set_completion,
    )

    response = client.patch(
        "/checklists/steps/101",
        json={"completed": True},
    )

    assert response.status_code == 422
    set_completion.assert_not_awaited()


def test_set_step_completion_requires_request_body(client, monkeypatch):
    """Требует тело запроса с полем completed."""
    set_completion = AsyncMock()
    monkeypatch.setattr(
        handler,
        "set_user_step_completion",
        set_completion,
    )

    response = client.patch(
        "/checklists/steps/101?user_id=5",
    )

    assert response.status_code == 422
    set_completion.assert_not_awaited()


def test_set_step_completion_rejects_invalid_body(client, monkeypatch):
    """Отклоняет тело запроса без обязательного поля completed."""
    set_completion = AsyncMock()
    monkeypatch.setattr(
        handler,
        "set_user_step_completion",
        set_completion,
    )

    response = client.patch(
        "/checklists/steps/101?user_id=5",
        json={"status": "completed"},
    )

    assert response.status_code == 422
    set_completion.assert_not_awaited()
