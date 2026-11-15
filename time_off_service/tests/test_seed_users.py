import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.seed_users import read_users


ROOT = Path(__file__).resolve().parents[2]


def test_json_seed_exactly_matches_ai_buddy():
    original = ROOT / "server" / "data" / "seed" / "users.json"
    copy = ROOT / "time_off_service" / "data" / "seed" / "users.json"
    assert copy.read_bytes() == original.read_bytes()
    users = read_users(copy)
    assert len(users) == 5
    assert {u.user_id: u.lead_id for u in users} == {1: 3, 2: 3, 3: None, 4: 3, 5: 3}
    assert {u.user_id: u.buddy_id for u in users} == {1: 2, 2: None, 3: None, 4: 2, 5: 2}


def test_seed_rejects_duplicate_ids(tmp_path):
    file = tmp_path / "users.json"
    file.write_text(json.dumps([{"user_id": 1}, {"user_id": 1}]))
    with pytest.raises(ValueError, match="Duplicate"):
        read_users(file)


def test_seed_rejects_unknown_or_self_lead(tmp_path):
    file = tmp_path / "users.json"
    file.write_text(json.dumps([{"user_id": 1, "lead_id": 2}]))
    with pytest.raises(ValueError, match="Invalid lead_id"):
        read_users(file)
    file.write_text(json.dumps([{"user_id": 1, "lead_id": 1}]))
    with pytest.raises(ValueError, match="Invalid lead_id"):
        read_users(file)


def test_seed_rejects_wrong_types(tmp_path):
    file = tmp_path / "users.json"
    file.write_text(json.dumps([{"user_id": "1", "lead_id": None}]))
    with pytest.raises(ValidationError):
        read_users(file)


def test_seed_rejects_invalid_buddy_reference(tmp_path):
    file = tmp_path / "users.json"
    file.write_text(json.dumps([{"user_id": 1, "buddy_id": 2}]))
    with pytest.raises(ValueError, match="Invalid buddy_id"):
        read_users(file)
    file.write_text(json.dumps([{"user_id": 1, "buddy_id": 1}]))
    with pytest.raises(ValueError, match="Invalid buddy_id"):
        read_users(file)
