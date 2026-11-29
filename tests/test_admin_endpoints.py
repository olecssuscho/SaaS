import pytest
from auth import create_access_token
from datetime import timedelta
@pytest.mark.parametrize("token",["","ss"])
def test_admin_not_work_due_to_problen_with_token(client,token):
    tenant = client.post("/tenant/register", json={"name":"Test sd"},
                              headers={"Authorization":f"Bearer {token}"})
    assert tenant.status_code == 401

def test_admin_not_work_due_to_fake_token(client):
    token = create_access_token(
        {"sub":"lelelel"},
        timedelta(-1)
    )
    tenant = client.post("/tenant/register", json={"name":"Test sd"},
                              headers={"Authorization":f"Bearer {token}"})
    assert tenant.status_code == 401

def test_admin_response_200(client,create_admin,add_tenants):
    res = client.get("/admin/tenants",headers={"Authorization":f"Bearer {create_admin["admin_token"]}"})
    assert res.status_code == 200
    assert isinstance(res.json()["items"],list)
    items = res.json()["items"]
    
    assert isinstance(items, list)
    assert len(items) > 0 
    assert "Acme Corp" in items[0]["name"]
    assert "Acme_Labs" in items[1]["name"]
    assert "Beta Inc" in items[2]["name"]
    assert "Gamma" in items[3]["name"]
    assert "Delta 50%" in items[4]["name"]

    for item in items:
        assert isinstance(item,dict)
        assert item["id"] is not None
        assert "name" in item

def test_admin_response_403(client,create_user):
    res = client.get("/admin/tenants",headers={"Authorization":f"Bearer {create_user["owner_token"]}"})
    assert res.status_code == 403