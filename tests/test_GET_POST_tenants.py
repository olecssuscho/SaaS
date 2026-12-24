from datetime import datetime, timezone
import pytest
from sqlalchemy import insert, select
from unittest.mock import patch
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from conftest import sync_engine
import models


def test_creation_work_correct(client, create_user):
    tenant = client.post(
        "/tenant/register",
        json={"name": "Test sd"},
        headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
    )
    assert tenant.status_code == 200


def test_creation_do_not_work_due_to_non_exist_token(client):
    tenant = client.post(
        "/tenant/register",
        json={"name": "Test sd"},
        headers={"Authorization": f"Bearer ss"},
    )
    assert tenant.status_code == 401


def test_creation_do_not_work_due_to_exist_company(client, create_user):
    tenant = client.post(
        "/tenant/register",
        json={"name": "Test sd"},
        headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
    )
    assert tenant.status_code == 200
    tenant_2 = client.post(
        "/tenant/register",
        json={"name": "Test sd"},
        headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
    )
    assert tenant_2.status_code == 409


def test_creation_to_not_work_due_not_exist_plan(client, create_user):
    with sync_engine.begin() as conn:
        conn.execute(models.PlanDB.__table__.delete())
    try:
        tenant = client.post(
            "/tenant/register",
            json={"name": "Test sd"},
            headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
        )
        assert tenant.status_code == 500
    finally:
        now = datetime.now(timezone.utc)
        with sync_engine.begin() as conn:
            conn.execute(
                insert(models.PlanDB).values(
                    name="Free",
                    price_cents=0,
                    max_links=50,
                    max_clicks_per_month=1000,
                    max_members=1,
                    analytics_retention_days=30,
                    allow_custom_domain=False,
                    allow_api=False,
                    is_active=True,
                    period_days=None,
                    created_at=now,
                )
            )
            conn.execute(
                insert(models.PlanDB).values(
                    name="Pro",
                    price_cents=900,
                    max_links=1000,
                    max_clicks_per_month=5000,
                    max_members=5,
                    analytics_retention_days=365,
                    allow_custom_domain=True,
                    allow_api=True,
                    is_active=True,
                    period_days=365,
                    created_at=now,
                )
            )


def test_creation_to_not_work_due_not_exist_status(client, create_user):
    with sync_engine.begin() as conn:
        conn.execute(models.StatusDB.__table__.delete())
    try:
        tenant = client.post(
            "/tenant/register",
            json={"name": "Test sd"},
            headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
        )
        assert tenant.status_code == 500
    finally:
        with sync_engine.begin() as conn:
            conn.execute(
                insert(models.StatusDB).values(
                    name="active", description="Subscription is active"
                )
            )
            conn.execute(
                insert(models.StatusDB).values(name="trial", description="Trial period")
            )
            conn.execute(
                insert(models.StatusDB).values(
                    name="past_due", description="Payment failed, grace period"
                )
            )
            conn.execute(
                insert(models.StatusDB).values(
                    name="canceled", description="Canceled, active until periodend"
                )
            )
            conn.execute(
                insert(models.StatusDB).values(
                    name="expired", description="Period ended, free limits apply"
                )
            )


def test_exception(client, create_user):
    with patch(
        "services.tenants.AsyncSession.commit", side_effect=SQLAlchemyError(".")
    ):
        tenant = client.post(
            "/tenant/register",
            json={"name": "Test sd"},
            headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
        )
    assert tenant.status_code == 500

    with sync_engine.begin() as conn:
        tenants = conn.execute(select(models.TenantDB)).all()
        members = conn.execute(select(models.TenantMembershipDB)).all()

    assert len(tenants) == 0
    assert len(members) == 0


def test_register_integrity_error(client, create_user):
    with patch(
        "services.tenants.AsyncSession.commit",
        side_effect=IntegrityError("statement", {}, Exception("duplicate")),
    ):
        tenant = client.post(
            "/tenant/register",
            json={"name": "Integrity tenant"},
            headers={"Authorization": f"Bearer {create_user['owner_token']}"},
        )

    assert tenant.status_code == 409


def test_get_response_401(client):
    tenant = client.get("/tenant/tenants", headers={"Authorization": f"Bearer ss"})
    assert tenant.status_code == 401


def test_get_empty_list(client, create_user):
    tenant = client.get(
        "/tenant/tenants",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert tenant.status_code == 200

    assert len(tenant.json()["items"]) == 0


def test_get_tenants_filter_plan_and_status(client, create_user):
    tenant = client.post(
        "/tenant/register",
        json={"name": "Filtered tenant"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert tenant.status_code == 200

    res = client.get(
        "/tenant/tenants",
        params={"plan": "Free", "status": "active"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )

    assert res.status_code == 200
    assert [item["name"] for item in res.json()["items"]] == ["Filtered tenant"]


def test_get_tenant_members(client, create_user):
    tenant = client.post(
        "/tenant/register",
        json={"name": "Members tenant"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert tenant.status_code == 200

    res = client.get(
        "/tenant/members",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )

    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["tenant_id"] == tenant.json()["id"]


def test_get_user_see_all_tenants(client, create_user):
    owner_org_1 = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_1.status_code == 200

    owner_org_2 = client.post(
        "/tenant/register",
        json={"name": "Also_owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_2.status_code == 200

    tenants = client.get(
        "/tenant/tenants",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert tenants.status_code == 200

    items = tenants.json()["items"]

    expected_names = ["Owner_org", "Also_owner_org"]

    assert len(items) == 2

    assert [item["name"] for item in items] == expected_names


def test_user_user_A_does_not_see_tenants_of_user_B(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200

    editor_org = client.post(
        "/tenant/register",
        json={"name": "Editor_org"},
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )
    assert editor_org.status_code == 200

    expected_names = ["Owner_org", "Editor_org"]

    tenants_of_owner = client.get(
        "/tenant/tenants",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert tenants_of_owner.status_code == 200
    assert len(tenants_of_owner.json()["items"]) == 1
    assert tenants_of_owner.json()["items"][0]["name"] == expected_names[0]

    tenants_of_editor = client.get(
        "/tenant/tenants",
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )
    assert tenants_of_editor.status_code == 200
    assert len(tenants_of_editor.json()["items"]) == 1
    assert tenants_of_editor.json()["items"][0]["name"] == expected_names[1]


def test_pagination_page_out_of_minimum_page(client, create_user):
    res = client.get(
        "/tenant/tenants?page=-1&size=2",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 422
    res = client.get(
        "/tenant/tenants?page=0&size=2",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 422


def test_pagination_page_out_of_size(client, create_user):
    res = client.get(
        "/tenant/tenants?page=1&size=-1",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 422
    res = client.get(
        "/tenant/tenants?page=1&size=0",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 422
    res = client.get(
        "/tenant/tenants?page=1&size=101",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 422


def test_pagination_page_out_of_range_of_pages(client, create_user):
    res = client.get(
        "/tenant/tenants?page=12&size=2",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 200
    assert res.json()["items"] == []
    assert res.json()["total"] == 0
    assert res.json()["size"] == 2
    assert res.json()["page"] == 12
    assert res.json()["pages"] == 0


@pytest.mark.parametrize(
    "page, expected_name",
    [(1, ["Acme Corp", "Acme_Labs"]), (2, ["Beta Inc", "Gamma"]), (3, ["Delta 50%"])],
)
def test_pagination_size_param(client, create_user, page, expected_name):
    owner_org_1 = client.post(
        "/tenant/register",
        json={"name": "Acme Corp"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_1.status_code == 200
    owner_org_2 = client.post(
        "/tenant/register",
        json={"name": "Acme_Labs"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_2.status_code == 200
    owner_org_3 = client.post(
        "/tenant/register",
        json={"name": "Beta Inc"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_3.status_code == 200
    owner_org_4 = client.post(
        "/tenant/register",
        json={"name": "Gamma"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_4.status_code == 200
    owner_org_5 = client.post(
        "/tenant/register",
        json={"name": "Delta 50%"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_5.status_code == 200

    res = client.get(
        f"/tenant/tenants?page={page}&size=2",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 200

    items = res.json()["items"]

    assert res.json()["total"] == 5
    assert res.json()["size"] == 2
    assert res.json()["page"] == page
    assert res.json()["pages"] == 3

    assert [item["name"] for item in items] == expected_name


@pytest.mark.parametrize(
    "expected_name, search, expected_search",
    [
        (["Acme Corp", "Acme_Labs"], "s", "Acme_Labs"),
        (["Beta Inc", "Gamma"], "e", "Beta Inc"),
        (["Delta 50%"], "50%", "Delta 50%"),
    ],
)
def test_pagination_search(client, create_user, expected_name, expected_search, search):
    statuses = []

    for name in expected_name:
        req = client.post(
            "/tenant/register",
            json={"name": f"{name}"},
            headers={"Authorization": f"Bearer {create_user['owner_token']}"},
        )
        statuses.append(req.status_code)

    for status in statuses:
        assert status == 200

    res = client.get(
        f"/tenant/tenants?page=1&size=2&search={search}",
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert res.status_code == 200

    items = res.json()["items"]

    assert items[0]["name"] == expected_search
