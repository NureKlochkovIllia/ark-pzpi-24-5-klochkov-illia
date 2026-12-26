from datetime import timedelta

from sqlalchemy import func, select

from app.models import JournalEntry, Measurement

from .conftest import NOW, record


async def count_rows(session, model=Measurement) -> int:
    return await session.scalar(select(func.count()).select_from(model))


async def test_batch_is_split_by_metric(session, node, send):
    response = await send(record(), firmware="1.2.3")
    assert response.status_code == 202
    assert response.json() == {"accepted": 1, "duplicates": 0, "rejected": []}
    assert await count_rows(session) == 4
    await session.refresh(node)
    assert node.last_seen_at == NOW
    assert node.firmware_version == "1.2.3"


async def test_repeated_batch_creates_no_duplicates(session, send):
    batch = [record(), record(NOW - timedelta(seconds=30))]
    await send(*batch)
    response = await send(*batch)
    assert response.json() == {"accepted": 0, "duplicates": 2, "rejected": []}
    assert await count_rows(session) == 8


async def test_duplicates_inside_one_batch_and_partial_overlap(session, send):
    first = await send(record(co2_ppm=800), record(co2_ppm=800))
    assert first.json() == {"accepted": 1, "duplicates": 1, "rejected": []}
    # Запис із новим каналом не є дублікатом, навіть коли інший канал уже є.
    second = await send(record(co2_ppm=800, humidity=40))
    assert second.json()["accepted"] == 1
    assert await count_rows(session) == 2


async def test_partly_broken_batch_keeps_good_records(session, send):
    response = await send(
        record(),
        {"at": "2026-12-23T11:00:00Z", "co2": 5},
        {"co2_ppm": 700},
        record(NOW + timedelta(minutes=6)),
        {"at": "2026-12-23T11:00:00Z", "co2_ppm": None},
        {"at": "2026-12-23T11:00:00Z", "co2_ppm": "many"},
        None,
    )
    assert response.status_code == 202
    assert response.json()["accepted"] == 1
    assert [(item["index"], item["reason"]) for item in response.json()["rejected"]] == [
        (1, "unknown_unit"),
        (2, "missing_time"),
        (3, "time_in_future"),
        (4, "no_values"),
        (5, "invalid_value"),
        (6, "invalid_value"),
    ]
    assert await count_rows(session) == 4


async def test_non_finite_numbers_do_not_break_batch(client, node_headers):
    body = '{"records": [{"at": "2026-12-23T11:00:00Z", "co2_ppm": NaN}]}'
    headers = node_headers | {"Content-Type": "application/json"}
    response = await client.post("/ingest/measurements", content=body, headers=headers)
    assert response.json()["rejected"] == [{"index": 0, "reason": "invalid_value"}]


async def test_range_defines_status(session, send):
    await send(record(co2_ppm=200, humidity=100, temp_f=68))
    rows = await session.scalars(select(Measurement))
    result = {row.metric_code: (row.value, row.status) for row in rows}
    assert result == {
        "co2": (200, "faulty"),
        "humidity": (100, "valid"),
        "temperature": (20, "valid"),
    }


async def test_batch_limit_and_bad_body(client, node_headers, send):
    assert (await send(*[record()] * 101)).status_code == 422
    for body in [{}, {"records": "x"}, {"records": [], "extra": 1}]:
        response = await client.post("/ingest/measurements", json=body, headers=node_headers)
        assert response.status_code == 422


async def test_ingest_requires_node_key(client, node):
    for headers in [{}, {"X-Node-Key": "wrong"}]:
        for path in ["/ingest/measurements", "/ingest/journal"]:
            response = await client.post(path, json={"records": []}, headers=headers)
            assert response.status_code == 401


async def test_node_button_starts_and_finishes_ventilation(client, session, node_headers):
    start = {"kind": "ventilation", "started_at": "2026-12-23T11:00:00Z"}
    end = start | {"ended_at": "2026-12-23T11:15:00Z"}

    async def post(body):
        return await client.post("/ingest/journal", json=body, headers=node_headers)

    created = await post(start)
    assert created.status_code == 201
    finished = await post(end)
    repeated = await post(start)
    assert finished.status_code == repeated.status_code == 200
    assert repeated.json()["id"] == created.json()["id"]
    assert repeated.json()["ended_at"] == "2026-12-23T11:15:00Z"
    assert await count_rows(session, JournalEntry) == 1


async def test_node_journal_rejects_bad_data(client, node_headers):
    for body in [
        {"kind": "party", "started_at": "2026-12-23T11:00:00Z"},
        {"kind": "ventilation"},
        {"started_at": "2026-12-23T13:00:00Z"},
        {"started_at": "2026-12-23T11:00:00Z", "ended_at": "2026-12-23T10:00:00Z"},
    ]:
        response = await client.post("/ingest/journal", json=body, headers=node_headers)
        assert response.status_code == 422, body
