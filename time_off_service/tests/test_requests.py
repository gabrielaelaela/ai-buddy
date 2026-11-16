from datetime import date, timedelta

import pytest


@pytest.mark.asyncio
async def test_create_get_and_list(client):
    day = (date.today() + timedelta(days=10)).isoformat()
    response = await client.post("/api/time-off/requests", json={"user_id": 1, "date": day})
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["user_id"] == 1
    assert created["manager_id"] == 3  # lead_id, not buddy_id=2
    assert created["date"] == day
    assert created["status"] == "pending"
    assert created["request_url"] == f"/api/time-off/requests/{created['request_id']}"
    assert created["created_at"]
    assert created["updated_at"]

    detail = await client.get(created["request_url"])
    assert detail.status_code == 200
    assert detail.json() == created

    for params in ({"user_id": 1}, {"manager_id": 3}):
        listing = await client.get("/api/time-off/requests", params=params)
        assert listing.status_code == 200
        assert [item["request_id"] for item in listing.json()] == [created["request_id"]]

    other = await client.get("/api/time-off/requests", params={"user_id": 2})
    assert other.json() == []


@pytest.mark.asyncio
async def test_approval_only_by_assigned_manager_and_once(client):
    day = (date.today() + timedelta(days=11)).isoformat()
    created = (await client.post("/api/time-off/requests", json={"user_id": 1, "date": day})).json()
    path = created["request_url"] + "/decision"
    forbidden = await client.patch(path, json={"manager_id": 2, "decision": "approved"})
    assert forbidden.status_code == 403

    result = await client.patch(path, json={"manager_id": 3, "decision": "approved"})
    assert result.status_code == 200
    assert result.json()["status"] == "approved"
    assert (await client.get(created["request_url"])).json()["status"] == "approved"

    duplicate = await client.patch(path, json={"manager_id": 3, "decision": "rejected"})
    assert duplicate.status_code == 409


@pytest.mark.asyncio
async def test_rejection_and_new_request_after_rejection(client):
    day = (date.today() + timedelta(days=12)).isoformat()
    payload = {"user_id": 1, "date": day}
    created = (await client.post("/api/time-off/requests", json=payload)).json()
    rejection = await client.patch(created["request_url"] + "/decision", json={"manager_id": 3, "decision": "rejected"})
    assert rejection.status_code == 200
    assert rejection.json()["status"] == "rejected"

    assert (await client.post(created["request_url"] + "/cancel", json={"user_id": 1})).status_code == 409
    second = await client.post("/api/time-off/requests", json=payload)
    assert second.status_code == 201
    assert second.json()["request_id"] != created["request_id"]


@pytest.mark.asyncio
@pytest.mark.parametrize("status_before_cancellation", ["pending"])
async def test_cancel_and_new_request(client, status_before_cancellation):
    day = (date.today() + timedelta(days=13)).isoformat()
    payload = {"user_id": 4, "date": day}
    created = (await client.post("/api/time-off/requests", json=payload)).json()
    if status_before_cancellation == "approved":
        approved = await client.patch(created["request_url"] + "/decision", json={"manager_id": 3, "decision": "approved"})
        assert approved.status_code == 200

    assert (await client.post(created["request_url"] + "/cancel", json={"user_id": 1})).status_code == 403
    cancelled = await client.post(created["request_url"] + "/cancel", json={"user_id": 4})
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert (await client.post(created["request_url"] + "/cancel", json={"user_id": 4})).status_code == 409
    assert (await client.patch(created["request_url"] + "/decision", json={"manager_id": 3, "decision": "approved"})).status_code == 409
    assert (await client.post("/api/time-off/requests", json=payload)).status_code == 201
    
@pytest.mark.asyncio
async def test_approved_request_cannot_be_cancelled(client):
    day = (date.today() + timedelta(days=13)).isoformat()

    created = (
        await client.post(
            "/api/time-off/requests",
            json={"user_id": 4, "date": day},
        )
    ).json()

    approved = await client.patch(
        created["request_url"] + "/decision",
        json={"manager_id": 3, "decision": "approved"},
    )
    assert approved.status_code == 200

    cancelled = await client.post(
        created["request_url"] + "/cancel",
        json={"user_id": 4},
    )

    assert cancelled.status_code == 409
    assert "Only pending requests can be cancelled" in cancelled.text


@pytest.mark.asyncio
async def test_duplicate_active_request_rejected_but_other_user_allowed(client):
    day = (date.today() + timedelta(days=20)).isoformat()
    payload = {"user_id": 1, "date": day}
    assert (await client.post("/api/time-off/requests", json=payload)).status_code == 201
    assert (await client.post("/api/time-off/requests", json=payload)).status_code == 409
    assert (await client.post("/api/time-off/requests", json={"user_id": 2, "date": day})).status_code == 201


@pytest.mark.asyncio
async def test_invalid_creation_and_actor_data(client):
    today = date.today()
    assert (await client.post("/api/time-off/requests", json={"user_id": 999, "date": today.isoformat()})).status_code == 404
    assert (await client.post("/api/time-off/requests", json={"user_id": 3, "date": today.isoformat()})).status_code == 409
    assert (await client.post("/api/time-off/requests", json={"user_id": 1, "date": (today - timedelta(days=1)).isoformat()})).status_code == 422
    assert (await client.post("/api/time-off/requests", json={"user_id": 0, "date": today.isoformat()})).status_code == 422
    assert (await client.post("/api/time-off/requests", json={"user_id": 1, "date": "invalid"})).status_code == 422
    assert (await client.post("/api/time-off/requests", json={"user_id": 1, "date": today.isoformat(), "other": 12})).status_code == 201
    assert (await client.get("/api/time-off/requests")).status_code == 422
    assert (await client.get("/api/time-off/requests/999")).status_code == 404
    assert (await client.patch("/api/time-off/requests/999/decision", json={"manager_id": 3, "decision": "approved"})).status_code == 404
    assert (await client.post("/api/time-off/requests/999/cancel", json={"user_id": 1})).status_code == 404


@pytest.mark.asyncio
async def test_only_valid_decisions(client):
    created = (await client.post("/api/time-off/requests", json={
        "user_id": 5, "date": (date.today() + timedelta(days=22)).isoformat(),
    })).json()
    invalid = await client.patch(created["request_url"] + "/decision", json={"manager_id": 3, "decision": "cancelled"})
    assert invalid.status_code == 422
    assert (await client.get(created["request_url"])).json()["status"] == "pending"
    

@pytest.mark.asyncio
async def test_list_requests_returns_requests_for_buddy(client):
    response = await client.post(
        "/api/time-off/requests",
        json={
            "user_id": 1,
            "date": "2099-12-31",
        },
    )

    assert response.status_code == 201

    response = await client.get(
        "/api/time-off/requests",
        params={"reviewer_id": 2},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
