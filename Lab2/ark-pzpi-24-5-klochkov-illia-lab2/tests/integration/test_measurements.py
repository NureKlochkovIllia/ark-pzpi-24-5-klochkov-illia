from datetime import timedelta

import pytest

from .conftest import NOW, record


@pytest.mark.parametrize("path", ["/metrics", "/rooms/1/measurements", "/rooms/1/latest"])
async def test_reading_requires_login(client, path):
    assert (await client.get(path)).status_code == 401


async def test_metrics_are_seeded_by_migration(client, viewer):
    body = (await client.get("/metrics", headers=viewer)).json()
    assert body["total"] == 4
    ranges = {item["code"]: (item["min_value"], item["max_value"]) for item in body["items"]}
    assert ranges == {
        "co2": (300, 10000),
        "pm25": (0, 1000),
        "temperature": (-40, 85),
        "humidity": (0, 100),
    }


async def test_history_is_filtered_and_paginated(client, viewer, room, send):
    moments = [NOW - timedelta(minutes=minutes) for minutes in (30, 20, 10)]
    await send(*[record(moment, co2_ppm=800, humidity=40) for moment in moments])
    path = f"/rooms/{room.id}/measurements"
    params = {"metric": "co2", "from": "2026-12-23T11:40:00Z", "to": "2026-12-23T13:50:00+02:00"}
    body = (await client.get(path, params=params, headers=viewer)).json()
    assert body["total"] == 2
    assert [item["measured_at"] for item in body["items"]] == [
        "2026-12-23T11:40:00Z",
        "2026-12-23T11:50:00Z",
    ]
    page = (await client.get(f"{path}?limit=2&offset=4", headers=viewer)).json()
    assert (page["total"], len(page["items"])) == (6, 2)


async def test_history_rejects_bad_query(client, viewer, room):
    path = f"/rooms/{room.id}/measurements"
    for query in [
        "metric=noise",
        "from=yesterday",
        "from=2026-12-23T10:00:00",
        "from=2026-12-23T11:00:00Z&to=2026-12-23T10:00:00Z",
        "limit=100000",
    ]:
        assert (await client.get(f"{path}?{query}", headers=viewer)).status_code == 422, query
    assert (await client.get("/rooms/99/measurements", headers=viewer)).status_code == 404


async def test_latest_returns_newest_value_of_every_metric(client, viewer, room, send, set_time):
    await send(record(NOW - timedelta(seconds=30), co2_ppm=900), record(co2_ppm=20000))
    path = f"/rooms/{room.id}/latest"

    items = (await client.get(path, headers=viewer)).json()["items"]
    latest = {item["metric_code"]: item for item in items}
    assert len(latest) == 4
    assert (latest["co2"]["value"], latest["co2"]["status"]) == (20000, "faulty")
    assert latest["co2"]["is_stale"] is False
    assert (latest["pm25"]["value"], latest["pm25"]["is_stale"]) == (None, True)

    set_time(NOW + timedelta(seconds=91))
    items = (await client.get(path, headers=viewer)).json()["items"]
    assert all(item["is_stale"] for item in items)


async def test_silent_channel_is_stale_while_node_is_online(client, viewer, room, send):
    await send(record(NOW - timedelta(hours=1), pm25_ugm3=9), record(co2_ppm=900, pm25_ugm3=None))
    items = (await client.get(f"/rooms/{room.id}/latest", headers=viewer)).json()["items"]
    stale = {item["metric_code"]: item["is_stale"] for item in items}
    assert (stale["co2"], stale["pm25"]) == (False, True)


async def test_latest_of_missing_room(client, viewer):
    assert (await client.get("/rooms/99/latest", headers=viewer)).status_code == 404
    assert (await client.get("/rooms/x/latest", headers=viewer)).status_code == 422
