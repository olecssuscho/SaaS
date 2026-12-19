import pytest
from auth import create_access_token
from datetime import timedelta


@pytest.mark.parametrize("token", ["", "ss"])
def test_admin_not_work_due_to_problen_with_token(client, token):
    tenant = client.post(
        "/tenant/register",
        json={"name": "Test sd"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert tenant.status_code == 401


def test_admin_not_work_due_to_fake_token(client):
    token = create_access_token({"sub": "lelelel"}, timedelta(-1))
    tenant = client.post(
        "/tenant/register",
        json={"name": "Test sd"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert tenant.status_code == 401


def test_admin_response_200(client, create_admin, add_tenants):
    res = client.get(
        "/admin/tenants",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 200
    assert isinstance(res.json()["items"], list)
    items = res.json()["items"]

    assert isinstance(items, list)
    assert len(items) > 0
    assert "Acme Corp" in items[0]["name"]
    assert "Acme_Labs" in items[1]["name"]
    assert "Beta Inc" in items[2]["name"]
    assert "Gamma" in items[3]["name"]
    assert "Delta 50%" in items[4]["name"]

    names = []
    for item in items:
        assert isinstance(item, dict)
        assert item["id"] is not None
        assert "name" in item
        names.append(item["name"])

    assert "Acme Corp" == names[0]
    assert "Acme_Labs" == names[1]
    assert "Beta Inc" == names[2]
    assert "Gamma" == names[3]
    assert "Delta 50%" == names[4]


def test_admin_response_403(client, create_user):
    res = client.get(
        "/admin/tenants",
        headers={"Authorization": f"Bearer {create_user["owner_token"]}"},
    )
    assert res.status_code == 403


@pytest.mark.parametrize(
    "page, expected_name",
    [(1, ["Acme Corp", "Acme_Labs"]), (2, ["Beta Inc", "Gamma"]), (3, ["Delta 50%"])],
)
def test_pagination_size_param(client, create_admin, add_tenants, page, expected_name):
    res = client.get(
        f"/admin/tenants?page={page}&size=2",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 200

    items = res.json()["items"]

    assert res.json()["total"] == 5
    assert res.json()["size"] == 2
    assert res.json()["page"] == page
    assert res.json()["pages"] == 3

    assert [item["name"] for item in items] == expected_name


def test_pagination_page_out_of_range_of_pages(client, create_admin, add_tenants):
    res = client.get(
        "/admin/tenants?page=12&size=2",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 200
    assert res.json()["items"] == []
    assert res.json()["total"] == 5
    assert res.json()["size"] == 2
    assert res.json()["page"] == 12
    assert res.json()["pages"] == 3


def test_pagination_page_out_of_minimum_page(client, create_admin, add_tenants):
    res = client.get(
        "/admin/tenants?page=-1&size=2",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 422
    res = client.get(
        "/admin/tenants?page=0&size=2",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 422


def test_pagination_page_out_of_size(client, create_admin, add_tenants):
    res = client.get(
        "/admin/tenants?page=1&size=-1",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 422
    res = client.get(
        "/admin/tenants?page=1&size=0",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 422
    res = client.get(
        "/admin/tenants?page=1&size=101",
        headers={"Authorization": f"Bearer {create_admin["admin_token"]}"},
    )
    assert res.status_code == 422


@pytest.mark.parametrize(
    "search, expected_search",
    [
        ("s", "Acme_Labs"),  # Acme Corp,Acme_Labs
        ("i", "Beta Inc"),  # Beta Inc,Gamma
        ("50%", "Delta 50%"),  # Delta 50%
    ],
)
def test_pagination_search(client, create_admin, add_tenants, expected_search, search):
    res = client.get(
        f"/admin/tenants?page=1&size=2&search={search}",
        headers={"Authorization": f"Bearer {create_admin['admin_token']}"},
    )
    assert res.status_code == 200

    items = res.json()["items"]

    assert items[0]["name"] == expected_search
