
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from pydantic import ValidationError

import src.seed_data as seed_data


@pytest.fixture
def valid_seed_files(tmp_path, monkeypatch):
    """Создаёт минимальный корректный набор JSON-файлов."""

    users = [
        {"user_id": 1, "name": "Test User"},
    ]

    checklists = [
        {
            "type": "frontend",
            "name": "Frontend",
            "icon_name": "frontend.svg",
            "steps": [
                {
                    "step_code": "frontend_html",
                    "step_number": 1,
                    "name": "Изучить HTML",
                    "description": "Основы HTML",
                    "duration_value": 3,
                    "duration_unit": "day",
                },
                {
                    "step_code": "frontend_css",
                    "step_number": 2,
                    "name": "Изучить CSS",
                    "description": None,
                    "duration_value": 1,
                    "duration_unit": "week",
                },
            ],
        },
    ]

    assignments = [
        {
            "user_id": 1,
            "checklist_type": "frontend",
        },
    ]

    (tmp_path / "users.json").write_text(
        json.dumps(users),
        encoding="utf-8",
    )
    (tmp_path / "checklists.json").write_text(
        json.dumps(checklists),
        encoding="utf-8",
    )
    (tmp_path / "user_checklists.json").write_text(
        json.dumps(assignments),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        seed_data,
        "read_users",
        lambda path: [
            SimpleNamespace(user_id=1)
        ],
    )

    return tmp_path


def test_read_seed_data_success(valid_seed_files):
    users, checklists, assignments = seed_data.read_seed_data(
        valid_seed_files
    )

    assert len(users) == 1
    assert len(checklists) == 1
    assert len(checklists[0].steps) == 2
    assert len(assignments) == 1

    assert checklists[0].type == "frontend"
    assert checklists[0].steps[0].step_code == "frontend_html"


def test_read_seed_data_empty_checklists(valid_seed_files):
    (valid_seed_files / "checklists.json").write_text(
        "[]",
        encoding="utf-8",
    )
    (valid_seed_files / "user_checklists.json").write_text(
        "[]",
        encoding="utf-8",
    )

    users, checklists, assignments = seed_data.read_seed_data(
        valid_seed_files
    )

    assert users
    assert checklists == []
    assert assignments == []


def test_read_seed_data_empty_assignments(
    valid_seed_files,
):
    (valid_seed_files / "user_checklists.json").write_text(
        "[]",
        encoding="utf-8",
    )

    users, checklists, assignments = seed_data.read_seed_data(
        valid_seed_files
    )

    assert users
    assert checklists
    assert assignments == []


def test_read_seed_data_missing_users_file(
    valid_seed_files,
    monkeypatch,
):
    monkeypatch.setattr(
        seed_data,
        "read_users",
        lambda path: (_ for _ in ()).throw(
            FileNotFoundError("users.json")
        ),
    )

    with pytest.raises(FileNotFoundError):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_missing_checklists_file(
    valid_seed_files,
):
    (valid_seed_files / "checklists.json").unlink()

    with pytest.raises(FileNotFoundError):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_invalid_checklists_json(
    valid_seed_files,
):
    (valid_seed_files / "checklists.json").write_text(
        "{invalid json",
        encoding="utf-8",
    )

    with pytest.raises(json.JSONDecodeError):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_invalid_assignments_json(
    valid_seed_files,
):
    (valid_seed_files / "user_checklists.json").write_text(
        "{invalid json",
        encoding="utf-8",
    )

    with pytest.raises(json.JSONDecodeError):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_invalid_checklist_schema(
    valid_seed_files,
):
    (valid_seed_files / "checklists.json").write_text(
        json.dumps([{"type": "frontend"}]),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_invalid_assignment_schema(
    valid_seed_files,
):
    (valid_seed_files / "user_checklists.json").write_text(
        json.dumps([{"user_id": -1, "checklist_type": "frontend"}]),
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_duplicate_checklist_type(
    valid_seed_files,
):
    checklist = json.loads(
        (valid_seed_files / "checklists.json").read_text(
            encoding="utf-8"
        )
    )

    checklist.append({
        **checklist[0],
        "steps": [],
    })

    (valid_seed_files / "checklists.json").write_text(
        json.dumps(checklist),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate checklist type",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_duplicate_step_code(
    valid_seed_files,
):
    checklist = json.loads(
        (valid_seed_files / "checklists.json").read_text(
            encoding="utf-8"
        )
    )

    checklist[0]["steps"][1]["step_code"] = "frontend_html"

    (valid_seed_files / "checklists.json").write_text(
        json.dumps(checklist),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate step_code",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_blank_checklist_name(
    valid_seed_files,
):
    checklist = json.loads(
        (valid_seed_files / "checklists.json").read_text(
            encoding="utf-8"
        )
    )

    checklist[0]["name"] = "   "

    (valid_seed_files / "checklists.json").write_text(
        json.dumps(checklist),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Blank checklist or step name",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_blank_step_name(
    valid_seed_files,
):
    checklist = json.loads(
        (valid_seed_files / "checklists.json").read_text(
            encoding="utf-8"
        )
    )

    checklist[0]["steps"][0]["name"] = " "

    (valid_seed_files / "checklists.json").write_text(
        json.dumps(checklist),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Blank checklist or step name",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_duplicate_step_number(
    valid_seed_files,
):
    checklist = json.loads(
        (valid_seed_files / "checklists.json").read_text(
            encoding="utf-8"
        )
    )

    checklist[0]["steps"][1]["step_number"] = 1

    (valid_seed_files / "checklists.json").write_text(
        json.dumps(checklist),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate step_number",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_duplicate_assignment(
    valid_seed_files,
):
    assignments = [
        {
            "user_id": 1,
            "checklist_type": "frontend",
        },
        {
            "user_id": 1,
            "checklist_type": "frontend",
        },
    ]

    (valid_seed_files / "user_checklists.json").write_text(
        json.dumps(assignments),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate checklist assignment",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_unknown_user_in_assignment(
    valid_seed_files,
):
    assignments = [
        {
            "user_id": 999,
            "checklist_type": "frontend",
        },
    ]

    (valid_seed_files / "user_checklists.json").write_text(
        json.dumps(assignments),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Unknown user or checklist in assignments",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_read_seed_data_unknown_checklist_in_assignment(
    valid_seed_files,
):
    assignments = [
        {
            "user_id": 1,
            "checklist_type": "backend",
        },
    ]

    (valid_seed_files / "user_checklists.json").write_text(
        json.dumps(assignments),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Unknown user or checklist in assignments",
    ):
        seed_data.read_seed_data(valid_seed_files)


def test_seed_step_validation():
    with pytest.raises(ValidationError):
        seed_data.SeedStep(
            step_code="Invalid_Code",
            step_number=1,
            name="Test",
            duration_value=1,
            duration_unit="day",
        )


def test_seed_step_invalid_duration_unit():
    with pytest.raises(ValidationError):
        seed_data.SeedStep(
            step_code="valid_code",
            step_number=1,
            name="Test",
            duration_value=1,
            duration_unit="year",
        )


def test_seed_checklist_invalid_icon():
    with pytest.raises(ValidationError):
        seed_data.SeedChecklist(
            type="frontend",
            name="Frontend",
            icon_name="../frontend.svg",
            steps=[],
        )


# ------------------------------------------------------------------
# import_seed_data
# ------------------------------------------------------------------


class FakeQuery:
    def __init__(self, model):
        self.model = model

    def where(self, *args, **kwargs):
        return self


class FakeInsert:
    def __init__(self, model):
        self.model = model

    def values(self, **kwargs):
        self.values_data = kwargs
        return self

    def on_conflict_do_nothing(self, **kwargs):
        self.conflict_options = kwargs
        return self


class FakeColumn:
    def __eq__(self, other):
        return ("eq", other)


class FakeChecklist:
    type = FakeColumn()

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)
        self.checklist_id = 10


class FakeChecklistStep:
    step_code = FakeColumn()

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class FakeUserChecklist:
    user_id = FakeColumn()
    checklist_id = FakeColumn()
    checklist_id = MagicMock()


@pytest.fixture
def fake_import_dependencies(monkeypatch):
    monkeypatch.setattr(
        seed_data,
        "select",
        lambda model: FakeQuery(model),
    )
    monkeypatch.setattr(
        seed_data,
        "insert",
        lambda model: FakeInsert(model),
    )
    monkeypatch.setattr(
        seed_data,
        "Checklist",
        FakeChecklist,
    )
    monkeypatch.setattr(
        seed_data,
        "ChecklistStep",
        FakeChecklistStep,
    )
    monkeypatch.setattr(
        seed_data,
        "UserChecklist",
        FakeUserChecklist,
    )

    return {
        "import_users": AsyncMock(),
    }


def make_import_data():
    checklist = seed_data.SeedChecklist(
        type="frontend",
        name="Frontend",
        icon_name="frontend.svg",
        steps=[
            seed_data.SeedStep(
                step_code="frontend_html",
                step_number=1,
                name="HTML",
                description=None,
                duration_value=3,
                duration_unit="day",
            ),
        ],
    )

    assignment = seed_data.SeedAssignment(
        user_id=1,
        checklist_type="frontend",
    )

    return (
        [SimpleNamespace(user_id=1)],
        [checklist],
        [assignment],
    )


@pytest.mark.asyncio
async def test_import_seed_data_success(
    monkeypatch,
    fake_import_dependencies,
):
    users, checklists, assignments = make_import_data()

    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)
    session.flush = AsyncMock()
    session.execute = AsyncMock()

    import_users_mock = fake_import_dependencies["import_users"]

    monkeypatch.setattr(
        seed_data,
        "import_users",
        import_users_mock,
    )

    await seed_data.import_seed_data(
        session,
        users,
        checklists,
        assignments,
    )

    import_users_mock.assert_awaited_once_with(session, users)

    assert session.add.call_count == 2
    assert session.flush.await_count == 2
    session.execute.assert_awaited_once()

    checklist = session.add.call_args_list[0].args[0]

    assert checklist.type == "frontend"
    assert checklist.name == "Frontend"
    assert checklist.icon_path == "/icons/frontend.svg"


@pytest.mark.asyncio
async def test_import_seed_data_existing_checklist(
    monkeypatch,
    fake_import_dependencies,
):
    users, checklists, assignments = make_import_data()

    existing_checklist = FakeChecklist(
        type="frontend",
        name="Old name",
        icon_path="/icons/old.svg",
    )

    session = MagicMock()
    session.scalar = AsyncMock(
        side_effect=[
            existing_checklist,
            None,
        ]
    )
    session.flush = AsyncMock()
    session.execute = AsyncMock()

    monkeypatch.setattr(
        seed_data,
        "import_users",
        AsyncMock(),
    )

    await seed_data.import_seed_data(
        session,
        users,
        checklists,
        assignments,
    )

    assert existing_checklist.name == "Frontend"
    assert existing_checklist.icon_path == "/icons/frontend.svg"

    # Существующий чек-лист не добавляется повторно.
    assert session.add.call_count == 1


@pytest.mark.asyncio
async def test_import_seed_data_existing_step(
    monkeypatch,
    fake_import_dependencies,
):
    users, checklists, assignments = make_import_data()

    existing_checklist = FakeChecklist(type="frontend")
    existing_checklist.checklist_id = 10

    existing_step = FakeChecklistStep(
        checklist_id=10,
        step_code="frontend_html",
    )

    session = MagicMock()
    session.scalar = AsyncMock(
        side_effect=[
            existing_checklist,
            existing_step,
        ]
    )
    session.flush = AsyncMock()
    session.execute = AsyncMock()

    monkeypatch.setattr(
        seed_data,
        "import_users",
        AsyncMock(),
    )

    await seed_data.import_seed_data(
        session,
        users,
        checklists,
        assignments,
    )

    assert existing_step.name == "HTML"
    assert existing_step.step_number == 1

    # Существующие чек-лист и шаг не добавляются повторно.
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_import_seed_data_step_belongs_to_another_checklist(
    monkeypatch,
    fake_import_dependencies,
):
    users, checklists, assignments = make_import_data()

    existing_checklist = FakeChecklist(type="frontend")
    existing_checklist.checklist_id = 10

    existing_step = FakeChecklistStep(
        checklist_id=20,
        step_code="frontend_html",
    )

    session = MagicMock()
    session.scalar = AsyncMock(
        side_effect=[
            existing_checklist,
            existing_step,
        ]
    )
    session.flush = AsyncMock()
    session.execute = AsyncMock()

    monkeypatch.setattr(
        seed_data,
        "import_users",
        AsyncMock(),
    )

    with pytest.raises(
        ValueError,
        match="Step code belongs to another checklist",
    ):
        await seed_data.import_seed_data(
            session,
            users,
            checklists,
            assignments,
        )

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_import_seed_data_without_assignments(
    monkeypatch,
    fake_import_dependencies,
):
    users, checklists, _ = make_import_data()

    session = MagicMock()
    session.scalar = AsyncMock(return_value=None)
    session.flush = AsyncMock()
    session.execute = AsyncMock()

    monkeypatch.setattr(
        seed_data,
        "import_users",
        AsyncMock(),
    )

    await seed_data.import_seed_data(
        session,
        users,
        checklists,
        [],
    )

    session.execute.assert_not_awaited()


# ------------------------------------------------------------------
# seed_demo_data
# ------------------------------------------------------------------


class FakeSessionContext:
    def __init__(self, session):
        self.session = session
        self.entered = False
        self.exited = False
        self.exception = None

    async def __aenter__(self):
        self.entered = True
        return self.session

    async def __aexit__(self, exc_type, exc_value, traceback):
        self.exited = True
        self.exception = exc_value
        return False


@pytest.mark.asyncio
async def test_seed_demo_data_success(monkeypatch, caplog):
    import logging

    users, checklists, assignments = make_import_data()

    session = MagicMock()
    context = FakeSessionContext(session)

    begin_mock = MagicMock(return_value=context)

    monkeypatch.setattr(
        seed_data,
        "read_seed_data",
        lambda: (users, checklists, assignments),
    )
    monkeypatch.setattr(
        seed_data,
        "session_factory",
        SimpleNamespace(begin=begin_mock),
    )

    import_mock = AsyncMock()

    monkeypatch.setattr(
        seed_data,
        "import_seed_data",
        import_mock,
    )

    with caplog.at_level(logging.INFO, logger="src.seed_data"):
        await seed_data.seed_demo_data()

    begin_mock.assert_called_once_with()

    import_mock.assert_awaited_once_with(
        session,
        users,
        checklists,
        assignments,
    )

    assert context.entered is True
    assert context.exited is True
    assert context.exception is None

    assert "Imported demo data" in caplog.text


@pytest.mark.asyncio
async def test_seed_demo_data_import_error(monkeypatch):
    users, checklists, assignments = make_import_data()

    session = MagicMock()
    context = FakeSessionContext(session)

    monkeypatch.setattr(
        seed_data,
        "read_seed_data",
        lambda: (users, checklists, assignments),
    )
    monkeypatch.setattr(
        seed_data,
        "session_factory",
        SimpleNamespace(
            begin=MagicMock(return_value=context)
        ),
    )

    import_mock = AsyncMock(
        side_effect=RuntimeError("Import failed")
    )

    monkeypatch.setattr(
        seed_data,
        "import_seed_data",
        import_mock,
    )

    with pytest.raises(RuntimeError, match="Import failed"):
        await seed_data.seed_demo_data()

    assert context.entered is True
    assert context.exited is True
    assert isinstance(context.exception, RuntimeError)


@pytest.mark.asyncio
async def test_seed_demo_data_read_error(monkeypatch):
    read_mock = MagicMock(
        side_effect=ValueError("Invalid seed data")
    )

    begin_mock = MagicMock()

    monkeypatch.setattr(
        seed_data,
        "read_seed_data",
        read_mock,
    )
    monkeypatch.setattr(
        seed_data,
        "session_factory",
        SimpleNamespace(begin=begin_mock),
    )

    with pytest.raises(
        ValueError,
        match="Invalid seed data",
    ):
        await seed_data.seed_demo_data()

    read_mock.assert_called_once_with()
    begin_mock.assert_not_called()
