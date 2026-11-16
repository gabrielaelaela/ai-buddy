
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

from fastapi.testclient import TestClient

from src.main import app

import src.handlers.curator as curator


# ---------------------------------------------------------------------
# Тестовые данные
# ---------------------------------------------------------------------

CURATOR_ID = 2


def make_trainee(
    user_id=1,
    name="Анна Смирнова",
    buddy_id=CURATOR_ID,
    lead_id=3,
    position="Backend-разработчик",
    department="Разработка",
    team="Платформа",
):
    return SimpleNamespace(
        user_id=user_id,
        name=name,
        buddy_id=buddy_id,
        lead_id=lead_id,
        position=position,
        department=department,
        team=team,
    )


def make_time_off_request(
    request_id=1,
    user_id=1,
    request_date="2026-11-20",
    status="pending",
):
    return {
        "request_id": request_id,
        "user_id": user_id,
        "date": request_date,
        "status": status,
    }


# ---------------------------------------------------------------------
# Мокирование базы данных
# ---------------------------------------------------------------------

class FakeScalars:
    def __init__(self, items):
        self.items = items

    def __iter__(self):
        return iter(self.items)


class FakeSession:
    def __init__(self, trainees):
        self.trainees = trainees

    async def scalars(self, statement):
        return FakeScalars(self.trainees)


class FakeSessionContext:
    def __init__(self, trainees):
        self.session = FakeSession(trainees)

    async def __aenter__(self):
        return self.session

    async def __aexit__(self, *args):
        pass


@pytest.fixture
def mock_session(monkeypatch):
    def set_trainees(trainees):
        monkeypatch.setattr(
            curator,
            "session_factory",
            lambda: FakeSessionContext(trainees),
        )

    return set_trainees


# ---------------------------------------------------------------------
# Мокирование микросервиса отгулов
# ---------------------------------------------------------------------

class FakeHTTPClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.get = AsyncMock(side_effect=self._get)
        self.url = None
        self.params = None
        self.timeout = None

    async def _get(self, url, params=None):
        self.url = url
        self.params = params

        if self.error:
            raise self.error

        return self.response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass



@pytest.fixture
def mock_http_client(monkeypatch):
    clients = []

    def set_response(response=None, error=None):
        def client_factory(*args, **kwargs):
            client = FakeHTTPClient(
                response=response,
                error=error,
            )
            client.timeout = kwargs.get("timeout")
            clients.append(client)
            return client

        monkeypatch.setattr(
            curator.httpx,
            "AsyncClient",
            client_factory,
        )

        return clients

    return set_response



@pytest.fixture
def mock_checklists(monkeypatch):
    checklists = AsyncMock(return_value=[])

    monkeypatch.setattr(
        curator,
        "get_user_checklists",
        checklists,
    )

    return checklists


def make_http_response(data, status_code=200):
    return httpx.Response(
        status_code,
        json=data,
        request=httpx.Request(
            "GET",
            "http://localhost:8001/api/time-off/requests",
        ),
    )


# ---------------------------------------------------------------------
# time_off_url
# ---------------------------------------------------------------------

def test_time_off_url_default(monkeypatch):
    monkeypatch.delenv("TIME_OFF_SERVICE_URL", raising=False)

    assert curator.time_off_url() == "http://localhost:8001"


def test_time_off_url_from_environment(monkeypatch):
    monkeypatch.setenv(
        "TIME_OFF_SERVICE_URL",
        "http://time-off-service:8001",
    )

    assert curator.time_off_url() == (
        "http://time-off-service:8001"
    )


def test_time_off_url_removes_trailing_slash(monkeypatch):
    monkeypatch.setenv(
        "TIME_OFF_SERVICE_URL",
        "http://time-off-service:8001///",
    )

    assert curator.time_off_url() == (
        "http://time-off-service:8001"
    )


# ---------------------------------------------------------------------
# get_dashboard: проверка доступа
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_forbidden_without_trainees(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([])

    with pytest.raises(HTTPException) as exc:
        await curator.get_dashboard(curator_id=CURATOR_ID)

    assert exc.value.status_code == 403
    assert exc.value.detail == (
        "Панель куратора доступна только сотрудникам, "
        "назначенным бадди"
    )

    mock_checklists.assert_not_awaited()


def test_dashboard_rejects_zero_curator_id():
    client = TestClient(app)

    response = client.get(
        "/api/curator/dashboard",
        params={"curator_id": 0},
    )

    assert response.status_code == 422
    
@pytest.mark.parametrize("curator_id", [0, -1])
def test_dashboard_rejects_invalid_curator_id(curator_id):
    client = TestClient(app)

    response = client.get(
        "/api/curator/dashboard",
        params={"curator_id": curator_id},
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------
# get_dashboard: стажёры
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_returns_trainee_information(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    trainee = make_trainee()

    mock_session([trainee])

    mock_checklists.return_value = [
        {
            "checklist_id": 1,
            "title": "Адаптация",
            "total": 4,
            "completed": 2,
        }
    ]

    mock_http_client(
        response=make_http_response([]),
    )

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["curator_id"] == CURATOR_ID
    assert len(result["trainees"]) == 1

    actual = result["trainees"][0]

    assert actual["user_id"] == 1
    assert actual["name"] == "Анна Смирнова"
    assert actual["position"] == "Backend-разработчик"
    assert actual["department"] == "Разработка"
    assert actual["team"] == "Платформа"


@pytest.mark.asyncio
async def test_dashboard_identifies_buddy_relationship(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([
        make_trainee(buddy_id=CURATOR_ID, lead_id=3),
    ])

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["trainees"][0]["relationship"] == [
        "Бадди"
    ]


@pytest.mark.asyncio
async def test_dashboard_identifies_lead_relationship(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([
        make_trainee(buddy_id=3, lead_id=CURATOR_ID),
    ])

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["trainees"][0]["relationship"] == [
        "Руководитель"
    ]


@pytest.mark.asyncio
async def test_dashboard_identifies_both_relationships(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([
        make_trainee(
            buddy_id=CURATOR_ID,
            lead_id=CURATOR_ID,
        ),
    ])

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["trainees"][0]["relationship"] == [
        "Бадди",
        "Руководитель",
    ]


@pytest.mark.asyncio
async def test_dashboard_returns_multiple_trainees(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    trainees = [
        make_trainee(
            user_id=1,
            name="Анна Смирнова",
        ),
        make_trainee(
            user_id=2,
            name="Иван Петров",
        ),
    ]

    mock_session(trainees)

    mock_checklists.return_value = []

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert len(result["trainees"]) == 2

    assert [
        item["name"] for item in result["trainees"]
    ] == [
        "Анна Смирнова",
        "Иван Петров",
    ]

    assert mock_checklists.await_count == 2


# ---------------------------------------------------------------------
# get_dashboard: прогресс чек-листов
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_calculates_checklist_progress(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    mock_checklists.return_value = [
        {
            "checklist_id": 1,
            "title": "Адаптация",
            "total": 5,
            "completed": 3,
        },
        {
            "checklist_id": 2,
            "title": "Обучение",
            "total": 5,
            "completed": 2,
        },
    ]

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    trainee = result["trainees"][0]

    assert trainee["total_steps"] == 10
    assert trainee["completed_steps"] == 5
    assert trainee["progress"] == 50


@pytest.mark.asyncio
async def test_dashboard_calculates_rounded_progress(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    mock_checklists.return_value = [
        {
            "checklist_id": 1,
            "title": "Адаптация",
            "total": 3,
            "completed": 1,
        }
    ]

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["trainees"][0]["progress"] == 33


@pytest.mark.asyncio
async def test_dashboard_returns_zero_progress_without_steps(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    mock_checklists.return_value = [
        {
            "checklist_id": 1,
            "title": "Адаптация",
            "total": 0,
            "completed": 0,
        }
    ]

    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    trainee = result["trainees"][0]

    assert trainee["total_steps"] == 0
    assert trainee["completed_steps"] == 0
    assert trainee["progress"] == 0


@pytest.mark.asyncio
async def test_dashboard_returns_checklists(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    checklists = [
        {
            "checklist_id": 1,
            "title": "Адаптация",
            "total": 3,
            "completed": 1,
        }
    ]

    mock_session([make_trainee()])
    mock_checklists.return_value = checklists
    mock_http_client(response=make_http_response([]))

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["trainees"][0]["checklists"] == checklists

    mock_checklists.assert_awaited_once_with(user_id=1)


# ---------------------------------------------------------------------
# get_dashboard: заявки на отгулы
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_returns_time_off_requests(
    monkeypatch,
    mock_session,
    mock_checklists,
    mock_http_client,
):
    monkeypatch.setenv(
        "TIME_OFF_SERVICE_URL",
        "http://time-off-service:8001/",
    )

    mock_session([make_trainee()])
    mock_http_client(
        response=make_http_response([
            make_time_off_request(),
        ]),
    )

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert len(result["time_off_requests"]) == 1

    assert result["time_off_requests"][0] == {
        "request_id": 1,
        "user_id": 1,
        "date": "2026-11-20",
        "status": "pending",
        "employee_name": "Анна Смирнова",
    }

    assert result["time_off_error"] is None


@pytest.mark.asyncio
async def test_dashboard_requests_time_off_by_reviewer_id(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    clients = mock_http_client(
        response=make_http_response([]),
    )

    await curator.get_dashboard(curator_id=CURATOR_ID)

    client = clients[-1]

    assert client.url == (
        "http://localhost:8001/api/time-off/requests"
    )
    assert client.params == {"reviewer_id": CURATOR_ID}
    assert client.timeout == 8.0


@pytest.mark.asyncio
async def test_dashboard_adds_employee_names_to_requests(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    trainees = [
        make_trainee(
            user_id=1,
            name="Анна Смирнова",
        ),
        make_trainee(
            user_id=2,
            name="Иван Петров",
        ),
    ]

    requests = [
        make_time_off_request(request_id=1, user_id=1),
        make_time_off_request(request_id=2, user_id=2),
    ]

    mock_session(trainees)
    mock_http_client(
        response=make_http_response(requests),
    )

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert [
        item["employee_name"]
        for item in result["time_off_requests"]
    ] == [
        "Анна Смирнова",
        "Иван Петров",
    ]


@pytest.mark.asyncio
async def test_dashboard_uses_default_name_for_unknown_trainee(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    mock_http_client(
        response=make_http_response([
            make_time_off_request(user_id=999),
        ]),
    )

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["time_off_requests"][0]["employee_name"] == (
        "Стажёр"
    )


@pytest.mark.asyncio
async def test_dashboard_returns_empty_time_off_requests(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    mock_http_client(
        response=make_http_response([]),
    )

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["time_off_requests"] == []
    assert result["time_off_error"] is None


# ---------------------------------------------------------------------
# get_dashboard: ошибки микросервиса
# ---------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dashboard_handles_http_error(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    response = make_http_response(
        {"detail": "Service unavailable"},
        status_code=503,
    )

    mock_http_client(response=response)

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["curator_id"] == CURATOR_ID
    assert len(result["trainees"]) == 1
    assert result["time_off_requests"] == []

    assert result["time_off_error"] == (
        "Не удалось загрузить заявки на отгулы. "
        "Проверьте, запущен ли микросервис."
    )


@pytest.mark.asyncio
async def test_dashboard_handles_connection_error(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    error = httpx.ConnectError(
        "Connection refused",
        request=httpx.Request(
            "GET",
            "http://localhost:8001",
        ),
    )

    mock_http_client(error=error)

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["trainees"]
    assert result["time_off_requests"] == []
    assert result["time_off_error"] == (
        "Не удалось загрузить заявки на отгулы. "
        "Проверьте, запущен ли микросервис."
    )


@pytest.mark.asyncio
async def test_dashboard_handles_timeout(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    error = httpx.TimeoutException(
        "Request timed out",
        request=httpx.Request(
            "GET",
            "http://localhost:8001",
        ),
    )

    mock_http_client(error=error)

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["time_off_requests"] == []
    assert result["time_off_error"] is not None


@pytest.mark.asyncio
async def test_dashboard_handles_invalid_json(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([make_trainee()])

    response = make_http_response([])

    response.json = lambda: (_ for _ in ()).throw(
        ValueError("Invalid JSON")
    )

    mock_http_client(response=response)

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert result["time_off_requests"] == []
    assert result["time_off_error"] == (
        "Не удалось загрузить заявки на отгулы. "
        "Проверьте, запущен ли микросервис."
    )


@pytest.mark.asyncio
async def test_dashboard_preserves_trainees_when_time_off_service_fails(
    mock_session,
    mock_checklists,
    mock_http_client,
):
    mock_session([
        make_trainee(user_id=1),
        make_trainee(user_id=2, name="Иван Петров"),
    ])

    error = httpx.ConnectError(
        "Connection refused",
        request=httpx.Request(
            "GET",
            "http://localhost:8001",
        ),
    )

    mock_http_client(error=error)

    result = await curator.get_dashboard(
        curator_id=CURATOR_ID,
    )

    assert len(result["trainees"]) == 2
    assert result["time_off_requests"] == []
    assert result["time_off_error"] is not None
