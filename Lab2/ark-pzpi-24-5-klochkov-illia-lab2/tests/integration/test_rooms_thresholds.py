import uuid

import pytest

from app.models import JournalEntry

from .conftest import NOW, record

NEW_ROOM = {"name": "Коворкінг", "floor": 2, "plan_x": 0.5, "plan_y": 0.5}
THRESHOLD = {"metric_code": "co2", "direction": "above", "limit_value": 900, "hysteresis": 50}


async def test_viewer_reads_rooms(client, viewer, room):
    listed = await client.get("/rooms", headers=viewer)
    assert listed.json()["total"] == 1
    single = await client.get(f"/rooms/{room.id}", headers=viewer)
    by_qr = await client.get(f"/rooms/by-qr/{room.qr_token}", headers=viewer)
    assert single.json() == by_qr.json() == listed.json()["items"][0]


async def test_missing_room_and_bad_identifiers(client, viewer):
    assert (await client.get("/rooms/999", headers=viewer)).status_code == 404
    assert (await client.get(f"/rooms/by-qr/{uuid.uuid4()}", headers=viewer)).status_code == 404
    for path in ["/rooms/by-qr/abc", "/rooms/abc", f"/rooms/{2**64}", "/rooms?offset=-1"]:
        assert (await client.get(path, headers=viewer)).status_code == 422


@pytest.mark.parametrize(
    "path", ["/rooms", "/rooms/1", f"/rooms/by-qr/{uuid.UUID(int=0)}", "/rooms/1/thresholds"]
)
async def test_reading_requires_login(client, path):
    assert (await client.get(path)).status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/rooms"),
        ("PATCH", "/rooms/1"),
        ("DELETE", "/rooms/1"),
        ("PUT", "/rooms/1/thresholds"),
    ],
)
async def test_changing_rooms_is_admin_only(client, operator, method, path):
    assert (await client.request(method, path, json=NEW_ROOM)).status_code == 401
    response = await client.request(method, path, json=NEW_ROOM, headers=operator)
    assert response.status_code == 403


async def test_new_room_gets_default_thresholds(client, admin):
    created = await client.post("/rooms", json=NEW_ROOM, headers=admin)
    assert created.status_code == 201
    assert created.json()["outdoor_co2_ppm"] == 420
    thresholds = await client.get(f"/rooms/{created.json()['id']}/thresholds", headers=admin)
    values = {
        (item["metric_code"], item["direction"]): (item["limit_value"], item["hysteresis"])
        for item in thresholds.json()["items"]
    }
    assert values == {
        ("co2", "above"): (1000, 100),
        ("pm25", "above"): (15, 3),
        ("temperature", "above"): (26, 0.5),
        ("temperature", "below"): (18, 0.5),
        ("humidity", "above"): (60, 3),
        ("humidity", "below"): (30, 3),
    }


async def test_room_update_and_delete(client, admin, room):
    changed = await client.patch(f"/rooms/{room.id}", json={"floor": 3}, headers=admin)
    assert changed.json()["floor"] == 3
    assert (await client.delete(f"/rooms/{room.id}", headers=admin)).status_code == 204
    assert (await client.delete(f"/rooms/{room.id}", headers=admin)).status_code == 404
    assert (await client.patch(f"/rooms/{room.id}", json={}, headers=admin)).status_code == 404


async def test_bad_room_data_and_duplicate_name(client, admin, room):
    for body in [
        NEW_ROOM | {"plan_x": 2},
        NEW_ROOM | {"name": " "},
        NEW_ROOM | {"name": "a\x00"},
        {"floor": 1},
    ]:
        assert (await client.post("/rooms", json=body, headers=admin)).status_code == 422
    nulled = await client.patch(f"/rooms/{room.id}", json={"name": None}, headers=admin)
    assert nulled.status_code == 422
    duplicate = await client.post("/rooms", json=NEW_ROOM | {"name": room.name}, headers=admin)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "room_name_taken"


async def test_room_with_measurements_cannot_be_deleted(client, session, admin, node, send):
    await send(record())
    # Навіть після перенесення вузла історія приміщення тримає його від видалення.
    other = await client.post("/rooms", json=NEW_ROOM, headers=admin)
    await client.patch(f"/nodes/{node.id}", json={"room_id": other.json()["id"]}, headers=admin)
    response = await client.delete("/rooms/1", headers=admin)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "room_has_measurements"


async def test_room_with_node_or_journal_cannot_be_deleted(client, session, admin, node):
    response = await client.delete(f"/rooms/{node.room_id}", headers=admin)
    assert response.json()["error"]["code"] == "room_has_nodes"
    session.add(JournalEntry(room_id=node.room_id, kind="cleaning", started_at=NOW))
    await session.delete(node)
    await session.commit()
    response = await client.delete("/rooms/1", headers=admin)
    assert response.json()["error"]["code"] == "room_has_journal"


async def test_thresholds_are_replaced(client, admin, room):
    path = f"/rooms/{room.id}/thresholds"
    response = await client.put(path, json={"items": [THRESHOLD]}, headers=admin)
    assert response.status_code == 200
    assert response.json() == {"items": [THRESHOLD], "total": 1}
    assert (await client.get(path, headers=admin)).json()["total"] == 1


@pytest.mark.parametrize(
    "items",
    [
        [THRESHOLD, THRESHOLD],
        [THRESHOLD | {"hysteresis": 0}],
        [THRESHOLD | {"limit_value": 20000}],
        [THRESHOLD | {"metric_code": "noise"}],
        [THRESHOLD | {"direction": "equal"}],
    ],
)
async def test_bad_thresholds_are_refused(client, admin, room, items):
    path = f"/rooms/{room.id}/thresholds"
    response = await client.put(path, json={"items": items}, headers=admin)
    assert response.status_code == 422


async def test_thresholds_of_missing_room(client, admin):
    assert (await client.get("/rooms/9/thresholds", headers=admin)).status_code == 404
    response = await client.put("/rooms/9/thresholds", json={"items": []}, headers=admin)
    assert response.status_code == 404
