from datetime import timedelta
import pytest
from sqlalchemy import select, and_, update
from conftest import sync_engine
import models
from auth import create_access_token

def test_add_member_success(client,create_user):
    owner_org = client.post("/tenant/register",json={"name":"Owner_org"},headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        conn.execute(update(models.TenantDB).where(models.TenantDB.id == tenant_id).values(plane_id=2))

    added_member = client.post(f"/tenant/{tenant_id}/members",json={"member_email":"member@test.com"},
                               headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert added_member.status_code == 201

    user = client.get("/user/me",headers={"Authorization":f"Bearer {create_user['member_token']}"})
    assert user.status_code == 200
    user_id = user.json()["id"]

    with sync_engine.begin() as conn:
        members_tenant = conn.execute(select(models.TenantMembershipDB).where(and_(models.TenantMembershipDB.tenant_id == tenant_id,
                                                                   models.TenantMembershipDB.user_id == user_id))).all()
    assert len(members_tenant) == 1
    assert members_tenant[0].tenant_role == "member"

@pytest.mark.parametrize(
    "token, expected_answer",
    [
        ("",401),
        ("ss",401),
        (create_access_token({"email":"owner@test.com"},timedelta(-1)),401)
    ]
)
def test_token(client,create_user,token,expected_answer):
    owner_org = client.post("/tenant/register",json={"name":"Owner_org"},headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        conn.execute(update(models.TenantDB).where(models.TenantDB.id == tenant_id).values(plane_id=2))

    added_member = client.post(f"/tenant/{tenant_id}/members",json={"member_email":"member@test.com"},
                               headers={"Authorization":f"Bearer {token}"})
    assert added_member.status_code == expected_answer

def test_non_exist_tenant_return_404(client,create_user):
    added_member = client.post("/tenant/0/members",json={"member_email":"member@test.com"},
                               headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert added_member.status_code == 404

def test_non_exist_user_return_404(client,create_user):
    owner_org = client.post("/tenant/register",json={"name":"Owner_org"},headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        conn.execute(update(models.TenantDB).where(models.TenantDB.id == tenant_id).values(plane_id=2))

    added_member = client.post(f"/tenant/{tenant_id}/members",json={"member_email":"meme@test.com"},
                               headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert added_member.status_code == 404

def test_add_role_condition(client,create_user):
    owner_org = client.post("/tenant/register",json={"name":"Owner_org"},headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        conn.execute(update(models.TenantDB).where(models.TenantDB.id == tenant_id).values(plane_id=2))

    added_member = client.post(f"/tenant/{tenant_id}/members",json={"member_email":"member@test.com"},
                               headers={"Authorization":f"Bearer {create_user['owner_token']}"})
    assert added_member.status_code == 201

    not_added_member = client.post(f"/tenant/{tenant_id}/members",json={"member_email":"member@test.com"},
                               headers={"Authorization":f"Bearer {create_user['member_token']}"})
    assert not_added_member.status_code == 403