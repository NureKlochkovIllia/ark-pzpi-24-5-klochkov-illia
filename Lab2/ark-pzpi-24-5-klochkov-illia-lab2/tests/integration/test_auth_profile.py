from datetime import UTC, datetime, timedelta

from app.core.security import create_access_token
from app.models import JournalEntry, Role

from .conftest import NOW, PASSWORD, auth_headers


async def login(client, email, password=PASSWORD):
    return await client.post("/auth/login", json={"email": email, "password": password})


async def test_login_returns_working_token(client, make_user, set_time):
    # Строк дії токена PyJWT звіряє із системним годинником.
    set_time(datetime.now(UTC))
    await make_user(Role.VIEWER, email="user@example.com")
    response = await login(client, "USER@example.com")
    assert response.status_code == 200
    token = response.json()["access_token"]
    profile = await client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert profile.json()["email"] == "user@example.com"
    assert "password_hash" not in profile.json()


async def test_login_refuses_wrong_password_unknown_and_inactive(client, make_user):
    await make_user(Role.VIEWER, email="user@example.com")
    await make_user(Role.VIEWER, email="off@example.com", is_active=False)
    for email, password in [
        ("user@example.com", "wrong-password"),
        ("nobody@example.com", PASSWORD),
        ("off@example.com", PASSWORD),
        ("user@example.com", "x" * 100),
    ]:
        response = await login(client, email, password)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "invalid_credentials"


async def test_login_rejects_bad_body_without_echoing_password(client):
    response = await client.post("/auth/login", json={"email": "bad", "password": "secret-value"})
    assert response.status_code == 422
    assert "secret-value" not in response.text


async def test_profile_requires_valid_token(client, make_user):
    user = await make_user()
    expired = create_access_token(user.id, NOW - timedelta(days=3650))
    for headers in [{}, {"Authorization": "Bearer junk"}, {"Authorization": f"Bearer {expired}"}]:
        for method, path in [("GET", "/users/me"), ("GET", "/users/me/export")]:
            assert (await client.request(method, path, headers=headers)).status_code == 401
        assert (await client.patch("/users/me", json={}, headers=headers)).status_code == 401
        assert (await client.delete("/users/me", headers=headers)).status_code == 401


async def test_inactive_user_token_stops_working(client, make_user):
    user = await make_user(is_active=False)
    assert (await client.get("/users/me", headers=auth_headers(user))).status_code == 401


async def test_profile_update_and_password_change(client, make_user):
    headers = auth_headers(await make_user(email="user@example.com"))
    change = {"full_name": "Нове Ім'я", "password": "another-password"}
    response = await client.patch(
        "/users/me", json=change | {"current_password": PASSWORD}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Нове Ім'я"
    assert (await login(client, "user@example.com", "another-password")).status_code == 200


async def test_profile_update_rejects_bad_data(client, viewer):
    for body in [
        {"role": "admin"},
        {"full_name": None},
        {"locale": "de"},
        {"password": "long-enough-password"},
        {"password": "long-enough-password", "current_password": "wrong"},
        {"password": "short", "current_password": PASSWORD},
    ]:
        response = await client.patch("/users/me", json=body, headers=viewer)
        assert response.status_code == 422, body


async def test_delete_account_keeps_journal_entries(client, session, make_user, room):
    user = await make_user(Role.OPERATOR)
    entry = JournalEntry(room_id=room.id, kind="cleaning", started_at=NOW, user_id=user.id)
    session.add(entry)
    await session.commit()
    headers = auth_headers(user)

    export = await client.get("/users/me/export", headers=headers)
    assert export.status_code == 200
    assert [item["id"] for item in export.json()["journal_entries"]] == [entry.id]

    assert (await client.delete("/users/me", headers=headers)).status_code == 204
    await session.refresh(entry)
    assert entry.user_id is None
    assert (await client.get("/users/me", headers=headers)).status_code == 401


async def test_last_admin_cannot_delete_own_account(client, admin):
    response = await client.delete("/users/me", headers=admin)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "last_admin"
