import pytest

ENTRY = {"kind": "cleaning", "people_present": True, "note": "Вологе прибирання"}


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/rooms/1/journal"), ("POST", "/rooms/1/journal"), ("PATCH", "/journal/1")],
)
async def test_journal_is_for_operators(client, viewer, method, path):
    assert (await client.request(method, path, json=ENTRY)).status_code == 401
    assert (await client.request(method, path, json=ENTRY, headers=viewer)).status_code == 403


async def test_operator_creates_finishes_and_lists(client, operator, room):
    path = f"/rooms/{room.id}/journal"
    created = await client.post(path, json=ENTRY, headers=operator)
    assert created.status_code == 201
    assert created.json()["started_at"] == "2026-12-23T12:00:00Z"
    assert created.json()["user_id"] == 1

    change = {"ended_at": "2026-12-23T12:30:00Z"}
    changed = await client.patch(f"/journal/{created.json()['id']}", json=change, headers=operator)
    assert changed.json()["ended_at"] == "2026-12-23T12:30:00Z"
    listed = (await client.get(path, headers=operator)).json()
    assert (listed["total"], listed["items"][0]["note"]) == (1, ENTRY["note"])


async def test_journal_rejects_bad_data(client, operator, room):
    path = f"/rooms/{room.id}/journal"
    early = {"ended_at": "2026-12-23T10:00:00Z"}
    for body in [ENTRY | early, ENTRY | {"kind": "party"}, ENTRY | {"note": "x" * 501}]:
        assert (await client.post(path, json=body, headers=operator)).status_code == 422
    await client.post(path, json=ENTRY, headers=operator)
    for body in [early, {"started_at": None}, {"user_id": 5}]:
        response = await client.patch("/journal/1", json=body, headers=operator)
        assert response.status_code == 422, body


async def test_journal_of_missing_records(client, operator):
    assert (await client.get("/rooms/9/journal", headers=operator)).status_code == 404
    assert (await client.post("/rooms/9/journal", json=ENTRY, headers=operator)).status_code == 404
    assert (await client.patch("/journal/9", json={}, headers=operator)).status_code == 404
