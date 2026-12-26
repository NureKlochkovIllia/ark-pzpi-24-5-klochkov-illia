import pytest

from app.models import Role

from .conftest import auth_headers

NEW_USER = {
    "email": "new@example.com",
    "full_name": "Новий",
    "password": "password-123",
    "role": "viewer",
}


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/users"), ("POST", "/users"), ("PATCH", "/users/1"), ("DELETE", "/users/1")],
)
async def test_user_management_is_admin_only(client, operator, method, path):
    assert (await client.request(method, path, json=NEW_USER)).status_code == 401
    response = await client.request(method, path, json=NEW_USER, headers=operator)
    assert response.status_code == 403


async def test_admin_creates_lists_updates_and_deletes(client, admin):
    created = await client.post("/users", json=NEW_USER, headers=admin)
    assert created.status_code == 201
    user_id = created.json()["id"]

    listed = await client.get("/users?limit=1&offset=1", headers=admin)
    assert listed.json()["total"] == 2
    assert len(listed.json()["items"]) == 1

    changed = await client.patch(f"/users/{user_id}", json={"role": "operator"}, headers=admin)
    assert changed.json()["role"] == "operator"
    assert (await client.delete(f"/users/{user_id}", headers=admin)).status_code == 204
    assert (await client.delete(f"/users/{user_id}", headers=admin)).status_code == 404


async def test_names_are_sorted_by_locale_rules(client, make_user):
    headers = auth_headers(await make_user(Role.ADMIN, full_name="Ярема"))
    for number, name in enumerate(["Іван", "Ганна", "Ґава"]):
        await make_user(email=f"u{number}@example.com", full_name=name)
    items = (await client.get("/users", headers=headers)).json()["items"]
    assert [item["full_name"] for item in items] == ["Ганна", "Ґава", "Іван", "Ярема"]


async def test_bad_user_data_is_refused(client, admin):
    for body in [NEW_USER | {"email": "bad"}, NEW_USER | {"role": "root"}, {"email": "a@b.com"}]:
        assert (await client.post("/users", json=body, headers=admin)).status_code == 422
    assert (await client.get("/users?limit=0", headers=admin)).status_code == 422
    assert (await client.patch("/users/999", json={}, headers=admin)).status_code == 404
    response = await client.patch("/users/1", json={"is_active": None}, headers=admin)
    assert response.status_code == 422


async def test_duplicate_email_conflicts(client, admin):
    await client.post("/users", json=NEW_USER, headers=admin)
    repeated = await client.post(
        "/users", json=NEW_USER | {"email": "NEW@example.com"}, headers=admin
    )
    assert repeated.status_code == 409
    renamed = await client.patch("/users/1", json={"email": "new@example.com"}, headers=admin)
    assert renamed.json()["error"]["code"] == "email_taken"


@pytest.mark.parametrize("change", [{"role": "viewer"}, {"is_active": False}, None])
async def test_last_active_admin_is_protected(client, admin, make_user, change):
    await make_user(Role.ADMIN, email="inactive@example.com", is_active=False)
    if change is None:
        response = await client.delete("/users/1", headers=admin)
    else:
        response = await client.patch("/users/1", json=change, headers=admin)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "last_admin"


async def test_admin_can_be_demoted_when_another_exists(client, admin, make_user):
    second = await make_user(Role.ADMIN, email="second@example.com")
    response = await client.patch(f"/users/{second.id}", json={"role": "viewer"}, headers=admin)
    assert response.status_code == 200
