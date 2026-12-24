import asyncio
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import insert, select
from sqlalchemy.exc import SQLAlchemyError

import models
from conftest import Async_Session, sync_engine
from services.tenants import get_link_services


def register_tenant(client, token, name="Links tenant"):
    response = client.post(
        "/tenant/register",
        json={"name": name},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    return response.json()["id"]


def test_add_link_success(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    response = client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/path"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["tenant_id"] == tenant_id
    assert body["original_url"] == "https://example.com/path"
    assert body["created_by"] > 0


def test_add_link_database_error(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    with patch(
        "services.tenants.create_link",
        side_effect=SQLAlchemyError("database error"),
    ):
        response = client.post(
            f"/tenant/{tenant_id}/link",
            json={"url": "https://example.com/error"},
            headers={"Authorization": f"Bearer {create_user['owner_token']}"},
        )

    assert response.status_code == 500


def test_get_all_links_success(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])
    headers = {"Authorization": f"Bearer {create_user['owner_token']}"}
    client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/one"},
        headers=headers,
    )
    client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/two"},
        headers=headers,
    )

    response = client.get(f"/tenant/{tenant_id}/link", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert {item["original_url"] for item in body["items"]} == {
        "https://example.com/one",
        "https://example.com/two",
    }


def test_get_all_links_filters(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])
    headers = {"Authorization": f"Bearer {create_user['owner_token']}"}
    client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/matching"},
        headers=headers,
    )
    client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/other"},
        headers=headers,
    )

    with sync_engine.begin() as conn:
        owner_id = conn.execute(
            select(models.UserDB.id).where(models.UserDB.email == "owner@test.com")
        ).scalar_one()

    response = client.get(
        f"/tenant/{tenant_id}/link",
        params={"created_by": owner_id, "url": "matching"},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["original_url"] == "https://example.com/matching"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/tenant/0/link"),
        ("get", "/tenant/0/link"),
    ],
)
def test_link_router_nonexistent_tenant(client, create_user, method, path):
    request_kwargs = {
        "headers": {"Authorization": f"Bearer {create_user['owner_token']}"},
    }
    if method == "post":
        request_kwargs["json"] = {"url": "https://example.com"}
    response = getattr(client, method)(path, **request_kwargs)
    assert response.status_code == 404


def test_add_link_non_member(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    response = client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com"},
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )

    assert response.status_code == 409


def test_add_link_low_role(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    with sync_engine.begin() as conn:
        editor_id = conn.execute(
            select(models.UserDB.id).where(models.UserDB.email == "editor@test.com")
        ).scalar_one()
        conn.execute(
            insert(models.TenantMembershipDB).values(
                tenant_id=tenant_id,
                user_id=editor_id,
                tenant_role="viewer",
                created_at=datetime.now(timezone.utc),
            )
        )

    response = client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com"},
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )

    assert response.status_code == 403
    


def test_add_link_allowed_member(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    with sync_engine.begin() as conn:
        editor_id = conn.execute(
            select(models.UserDB.id).where(models.UserDB.email == "editor@test.com")
        ).scalar_one()
        conn.execute(
            insert(models.TenantMembershipDB).values(
                tenant_id=tenant_id,
                user_id=editor_id,
                tenant_role="member",
                created_at=datetime.now(timezone.utc),
            )
        )

    response = client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com"},
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )

    assert response.status_code == 201


def test_get_links_non_member(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    response = client.get(
        f"/tenant/{tenant_id}/link",
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )

    assert response.status_code == 409


def test_get_links_viewer_member(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    with sync_engine.begin() as conn:
        editor_id = conn.execute(
            select(models.UserDB.id).where(models.UserDB.email == "editor@test.com")
        ).scalar_one()
        conn.execute(
            insert(models.TenantMembershipDB).values(
                tenant_id=tenant_id,
                user_id=editor_id,
                tenant_role="viewer",
                created_at=datetime.now(timezone.utc),
            )
        )

    response = client.get(
        f"/tenant/{tenant_id}/link",
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )

    assert response.status_code == 200


def test_get_all_links_nonexistent_tenant(client, create_user):
    response = client.get(
        "/tenant/0/link",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Tenant not exist"


def test_get_link_nonexistent_tenant(client, create_user):
    response = client.get(
        "/tenant/0/link/0",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Tenant not exist"


def test_get_link_non_member(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])

    response = client.get(
        f"/tenant/{tenant_id}/link/0",
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Member was not in tenant"


def test_get_link_router_success(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])
    headers = {"Authorization": f"Bearer {create_user['owner_token']}"}
    created = client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/single"},
        headers=headers,
    )
    link_id = created.json()["id"]

    response = client.get(f"/tenant/{tenant_id}/link/{link_id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["id"] == link_id
    assert response.json()["tenant_id"] == tenant_id
    assert response.json()["original_url"] == "https://example.com/single"


def test_get_link_router_rejects_link_from_other_tenant(client, create_user):
    first_tenant_id = register_tenant(
        client, create_user["owner_token"], name="First links tenant"
    )
    second_tenant_id = register_tenant(
        client, create_user["owner_token"], name="Second links tenant"
    )
    headers = {"Authorization": f"Bearer {create_user['owner_token']}"}
    created = client.post(
        f"/tenant/{first_tenant_id}/link",
        json={"url": "https://example.com/other-tenant"},
        headers=headers,
    )
    link_id = created.json()["id"]

    response = client.get(
        f"/tenant/{second_tenant_id}/link/{link_id}",
        headers=headers,
    )

    assert response.status_code == 404


def test_get_link_service_success(client, create_user):
    tenant_id = register_tenant(client, create_user["owner_token"])
    headers = {"Authorization": f"Bearer {create_user['owner_token']}"}
    created = client.post(
        f"/tenant/{tenant_id}/link",
        json={"url": "https://example.com/service"},
        headers=headers,
    )
    link_id = created.json()["id"]

    async def exercise_service():
        async with Async_Session() as db:
            user = (
                await db.execute(
                    select(models.UserDB).where(
                        models.UserDB.email == "owner@test.com"
                    )
                )
            ).scalar_one()
            link = await get_link_services(tenant_id, link_id, user, db)
            assert link.id == link_id
            assert link.tenant_id == tenant_id
            assert link.original_url == "https://example.com/service"

    asyncio.run(exercise_service())