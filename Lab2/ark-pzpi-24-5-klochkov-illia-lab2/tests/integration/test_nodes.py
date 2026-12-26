import pytest

from .conftest import record


def new_node(room_id: int) -> dict:
    return {"room_id": room_id, "serial": "AQ-2", "name": "Вузол 2"}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/nodes"),
        ("POST", "/nodes"),
        ("PATCH", "/nodes/1"),
        ("DELETE", "/nodes/1"),
        ("POST", "/nodes/1/rotate-key"),
    ],
)
async def test_nodes_are_admin_only(client, operator, method, path):
    body = new_node(1)
    assert (await client.request(method, path, json=body)).status_code == 401
    assert (await client.request(method, path, json=body, headers=operator)).status_code == 403


async def ingest_with_key(client, key: str):
    return await client.post(
        "/ingest/measurements", json={"records": [record()]}, headers={"X-Node-Key": key}
    )


async def test_key_is_shown_once_and_works(client, admin, room):
    created = await client.post("/nodes", json=new_node(room.id), headers=admin)
    assert created.status_code == 201
    listed = await client.get("/nodes", headers=admin)
    assert listed.json()["total"] == 1
    assert "api_key" not in listed.json()["items"][0]
    assert (await ingest_with_key(client, created.json()["api_key"])).status_code == 202


async def test_rotated_key_replaces_old_one(client, admin, node, node_headers):
    rotated = await client.post(f"/nodes/{node.id}/rotate-key", headers=admin)
    assert rotated.status_code == 200
    assert (await ingest_with_key(client, node_headers["X-Node-Key"])).status_code == 401
    assert (await ingest_with_key(client, rotated.json()["api_key"])).status_code == 202


async def test_inactive_node_is_refused(client, admin, node, node_headers):
    changed = await client.patch(f"/nodes/{node.id}", json={"is_active": False}, headers=admin)
    assert changed.json()["is_active"] is False
    assert (await ingest_with_key(client, node_headers["X-Node-Key"])).status_code == 401


async def test_bad_node_data(client, admin, node):
    assert (await client.post("/nodes", json=new_node(999), headers=admin)).status_code == 404
    moved = await client.patch(f"/nodes/{node.id}", json={"room_id": 999}, headers=admin)
    assert moved.status_code == 404
    assert (await client.post("/nodes", json={"serial": "x"}, headers=admin)).status_code == 422
    nulled = await client.patch(f"/nodes/{node.id}", json={"name": None}, headers=admin)
    assert nulled.status_code == 422
    duplicate = new_node(node.room_id) | {"serial": node.serial}
    response = await client.post("/nodes", json=duplicate, headers=admin)
    assert response.json()["error"]["code"] == "serial_taken"
    for method, path in [("PATCH", "/nodes/999"), ("DELETE", "/nodes/999")]:
        assert (await client.request(method, path, json={}, headers=admin)).status_code == 404
    assert (await client.post("/nodes/999/rotate-key", headers=admin)).status_code == 404


async def test_node_delete(client, admin, node):
    assert (await client.delete(f"/nodes/{node.id}", headers=admin)).status_code == 204


async def test_node_with_measurements_is_not_deleted(client, admin, node, send):
    await send(record())
    response = await client.delete(f"/nodes/{node.id}", headers=admin)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "node_has_measurements"
