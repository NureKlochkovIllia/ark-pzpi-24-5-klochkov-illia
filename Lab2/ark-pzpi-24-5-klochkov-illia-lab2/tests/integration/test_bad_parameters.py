"""Хибні параметри шляху та запиту на всіх ендпоінтах, що їх приймають."""

import pytest


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/users?offset=-1"),
        ("GET", "/nodes?limit=0"),
        ("GET", "/rooms/1/journal?limit=abc"),
        ("GET", "/rooms/0/thresholds"),
        ("DELETE", "/users/abc"),
        ("DELETE", "/rooms/0"),
        ("DELETE", "/nodes/abc"),
        ("PATCH", "/nodes/0"),
        ("POST", "/nodes/abc/rotate-key"),
        ("PATCH", "/journal/abc"),
    ],
)
async def test_bad_parameter_is_refused(client, admin, method, path):
    response = await client.request(method, path, json={}, headers=admin)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_viewer_reads_thresholds(client, viewer, room):
    response = await client.get(f"/rooms/{room.id}/thresholds", headers=viewer)
    assert response.status_code == 200
