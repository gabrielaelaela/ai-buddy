
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

import src.seed_users as seed_users


@pytest.fixture
def valid_users():
    return [
        {
            "user_id": 1,
            "name": "Иван Иванов",
            "position": "Разработчик",
            "department": "Разработка",
            "team": "Frontend",
            "buddy_id": 2,
            "lead_id": None,
        },
        {
            "user_id": 2,
            "name": "Петр Петров",
            "position": "Тимлид",
            "department": "Разработка",
            "team": None,
            "buddy_id": None,
            "lead_id": 1,
        },
    ]


@pytest.fixture
def users_file(tmp_path, valid_users):
    path = tmp_path / "users.json"
    path.write_text(
        json.dumps(valid_users, ensure_ascii=False),
        encoding="utf-8",
    )
    return path


# ------------------------------------------------------------------
# DemoUser validation
# ------------------------------------------------------------------


def test_demo_user_valid():
    user = seed_users.DemoUser(
        user_id=1,
        name="Иван",
        position="Разработчик",
        department="Разработка",
    )

    assert user.user_id == 1
    assert user.name == "Иван"
    assert user.team is None
    assert user.buddy_id is None
    assert user.lead_id is None


def test_demo_user_with_all_fields():
    user = seed_users.DemoUser(
        user_id=1,
        name="Иван",
        position="Разработчик",
        department="Разработка",
        team="Backend",
        buddy_id=2,
        lead_id=3,
    )

    assert user.team == "Backend"
    assert user.buddy_id == 2
    assert user.lead_id == 3


@pytest.mark.parametrize(
    "field,value",
    [
        ("user_id", 0),
        ("user_id", -1),
        ("user_id", 9223372036854775808),
        ("name", ""),
        ("position", ""),
        ("department", ""),
        ("team", "x" * 256),
        ("name", "x" * 256),
        ("position", "x" * 256),
        ("department", "x" * 256),
        ("buddy_id", 0),
        ("buddy_id", -1),
        ("lead_id", 0),
        ("lead_id", -1),
    ],
)
def test_demo_user_invalid_fields(field, value):
    data = {
        "user_id": 1,
        "name": "Иван",
        "position": "Разработчик",
        "department": "Разработка",
    }
    data[field] = value

    with pytest.raises(ValidationError):
        seed_users.DemoUser(**data)


@pytest.mark.parametrize(
    "field",
    ["name", "position", "department"],
)
def test_demo_user_blank_required_fields(field):
    data = {
        "user_id": 1,
        "name": "Иван",
        "position": "Разработчик",
        "department": "Разработка",
    }
    data[field] = "   "

    with pytest.raises(ValidationError):
        seed_users.DemoUser(**data)


def test_demo_user_extra_field_forbidden():
    with pytest.raises(ValidationError):
        seed_users.DemoUser(
            user_id=1,
            name="Иван",
            position="Разработчик",
            department="Разработка",
            unknown="value",
        )


def test_demo_user_strict_types():
    with pytest.raises(ValidationError):
        seed_users.DemoUser(
            user_id="1",
            name="Иван",
            position="Разработчик",
            department="Разработка",
        )


# ------------------------------------------------------------------
# read_users
# ------------------------------------------------------------------


def test_read_users_success(users_file):
    users = seed_users.read_users(users_file)

    assert len(users) == 2

    assert users[0].user_id == 1
    assert users[0].name == "Иван Иванов"
    assert users[0].buddy_id == 2

    assert users[1].user_id == 2
    assert users[1].lead_id == 1


def test_read_users_empty_list(tmp_path):
    path = tmp_path / "users.json"
    path.write_text("[]", encoding="utf-8")

    assert seed_users.read_users(path) == []


def test_read_users_missing_file(tmp_path):
    path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError):
        seed_users.read_users(path)


def test_read_users_invalid_json(tmp_path):
    path = tmp_path / "users.json"
    path.write_text("{invalid", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        seed_users.read_users(path)


@pytest.mark.parametrize(
    "content",
    [
        "{}",
        '"users"',
        "123",
        "null",
    ],
)
def test_read_users_not_a_list(tmp_path, content):
    path = tmp_path / "users.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="users.json must contain a list",
    ):
        seed_users.read_users(path)


def test_read_users_invalid_user_schema(tmp_path):
    path = tmp_path / "users.json"
    path.write_text(
        json.dumps([{"user_id": 1}]),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        seed_users.read_users(path)


def test_read_users_duplicate_user_id(tmp_path):
    user = {
        "user_id": 1,
        "name": "Иван",
        "position": "Разработчик",
        "department": "Разработка",
    }

    path = tmp_path / "users.json"
    path.write_text(
        json.dumps([user, user]),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate user_id",
    ):
        seed_users.read_users(path)


@pytest.mark.parametrize(
    "field,linked_id",
    [
        ("buddy_id", 1),
        ("lead_id", 1),
        ("buddy_id", 999),
        ("lead_id", 999),
    ],
)
def test_read_users_invalid_reference(
    tmp_path,
    field,
    linked_id,
):
    user = {
        "user_id": 1,
        "name": "Иван",
        "position": "Разработчик",
        "department": "Разработка",
        field: linked_id,
    }

    path = tmp_path / "users.json"
    path.write_text(
        json.dumps([user]),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Invalid buddy/lead reference",
    ):
        seed_users.read_users(path)


def test_read_users_reference_to_another_user(users_file):
    users = seed_users.read_users(users_file)

    assert users[0].buddy_id == users[1].user_id
    assert users[1].lead_id == users[0].user_id


# ------------------------------------------------------------------
# import_users
# ------------------------------------------------------------------


class FakeColumn:
    def __eq__(self, other):
        return ("eq", other)


class FakeExcluded:
    def __getattr__(self, name):
        return f"excluded.{name}"


class FakeInsert:
    def __init__(self, model):
        self.model = model
        self.values_data = None
        self.conflict_options = None
        self.excluded = FakeExcluded()

    def values(self, **kwargs):
        self.values_data = kwargs
        return self

    def on_conflict_do_update(self, **kwargs):
        self.conflict_options = kwargs
        return self


class FakeUpdate:
    def __init__(self, model):
        self.model = model
        self.where_condition = None
        self.values_data = None

    def where(self, condition):
        self.where_condition = condition
        return self

    def values(self, **kwargs):
        self.values_data = kwargs
        return self


class FakeUser:
    user_id = FakeColumn()


@pytest.fixture
def import_mocks(monkeypatch):
    insert_statements = []
    update_statements = []

    def fake_insert(model):
        statement = FakeInsert(model)
        insert_statements.append(statement)
        return statement

    def fake_update(model):
        statement = FakeUpdate(model)
        update_statements.append(statement)
        return statement

    monkeypatch.setattr(seed_users, "User", FakeUser)
    monkeypatch.setattr(seed_users, "insert", fake_insert)
    monkeypatch.setattr(seed_users, "update", fake_update)
    monkeypatch.setattr(
        seed_users,
        "text",
        lambda query: query,
    )

    return {
        "insert_statements": insert_statements,
        "update_statements": update_statements,
    }


@pytest.mark.asyncio
async def test_import_users_empty_list():
    session = MagicMock()
    session.execute = AsyncMock()

    await seed_users.import_users(session, [])

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_users_success(
    users_file,
    import_mocks,
):
    users = seed_users.read_users(users_file)

    session = MagicMock()
    session.execute = AsyncMock()

    await seed_users.import_users(session, users)

    # LOCK + 2 upsert + 2 update + setval.
    assert session.execute.await_count == 6

    # Проверяем блокировку таблицы.
    first_query = session.execute.await_args_list[0].args[0]

    assert "LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE" in first_query

    # Проверяем upsert.
    insert_statements = import_mocks["insert_statements"]

    assert len(insert_statements) == 2

    first_insert = insert_statements[0]

    assert first_insert.values_data == {
        "user_id": 1,
        "name": "Иван Иванов",
        "position": "Разработчик",
        "department": "Разработка",
        "team": "Frontend",
    }

    assert first_insert.conflict_options["index_elements"] == [
        FakeUser.user_id
    ]

    assert first_insert.conflict_options["set_"] == {
        "name": "excluded.name",
        "position": "excluded.position",
        "department": "excluded.department",
        "team": "excluded.team",
    }

    # Проверяем обновление buddy и lead.
    update_statements = import_mocks["update_statements"]

    assert len(update_statements) == 2

    assert update_statements[0].values_data == {
        "buddy_id": 2,
        "lead_id": None,
    }

    assert update_statements[1].values_data == {
        "buddy_id": None,
        "lead_id": 1,
    }

    assert update_statements[0].where_condition == ("eq", 1)
    assert update_statements[1].where_condition == ("eq", 2)

    # Последний запрос обновляет sequence.
    last_query = session.execute.await_args_list[-1].args[0]

    assert "setval" in last_query
    assert "pg_get_serial_sequence" in last_query


@pytest.mark.asyncio
async def test_import_users_single_user_without_links(
    tmp_path,
    import_mocks,
):
    path = tmp_path / "users.json"

    path.write_text(
        json.dumps([
            {
                "user_id": 5,
                "name": "Тест",
                "position": "Стажёр",
                "department": "Разработка",
            }
        ]),
        encoding="utf-8",
    )

    users = seed_users.read_users(path)

    session = MagicMock()
    session.execute = AsyncMock()

    await seed_users.import_users(session, users)

    assert session.execute.await_count == 4

    assert len(import_mocks["insert_statements"]) == 1
    assert len(import_mocks["update_statements"]) == 1

    assert import_mocks["update_statements"][0].values_data == {
        "buddy_id": None,
        "lead_id": None,
    }


@pytest.mark.asyncio
async def test_import_users_profiles_exclude_references(
    users_file,
    import_mocks,
):
    users = seed_users.read_users(users_file)

    session = MagicMock()
    session.execute = AsyncMock()

    await seed_users.import_users(session, users)

    for statement in import_mocks["insert_statements"]:
        assert "buddy_id" not in statement.values_data
        assert "lead_id" not in statement.values_data


@pytest.mark.asyncio
async def test_import_users_does_not_commit(
    users_file,
    import_mocks,
):
    users = seed_users.read_users(users_file)

    session = MagicMock()
    session.execute = AsyncMock()

    await seed_users.import_users(session, users)

    session.commit.assert_not_called()
    session.rollback.assert_not_called()
