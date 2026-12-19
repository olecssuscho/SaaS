from datetime import timedelta
import pytest
from auth import create_access_token
from conftest import sync_engine
import models
from sqlalchemy import and_, delete, select,update

def test_PATCH_member_success(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        pro_id = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_id)
            .values(plane_id=pro_id)
        )

    added_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 201

    member_id = added_member.json()["User id"]

    patched_member = client.patch(
        f"/tenant/{tenant_id}/members/{member_id}",
        json = {"role":"viewer"},
        headers={"Authorization":f"Bearer {create_user['owner_token']}"}
    )
    assert patched_member.status_code == 200

@pytest.mark.parametrize(
    "token, expected_answer",
    [
        ("", 401),
        ("ss", 401),
        (create_access_token({"email": "owner@test.com"}, timedelta(-1)), 401),
    ],
)
def test_token(client, create_user, token, expected_answer):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        pro_id = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_id)
            .values(plane_id=pro_id)
        )

    added_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 201

    member_id = added_member.json()["User id"]
    patched_member = client.patch(
    f"/tenant/{tenant_id}/members/{member_id}",
    json = {"role":"viewer"},
    headers={"Authorization":f"Bearer {token}"}
    )
    assert patched_member.status_code == expected_answer


def test_non_exist_tenant_return_404(client, create_user):
    added_member = client.patch(
        "/tenant/0/members/3",
        json = {"role":"viewer"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 404


def test_non_exist_user_return_404(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        pro_id = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_id)
            .values(plane_id=pro_id)
        )

    added_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 201

    added_member = client.patch(
    f"/tenant/{tenant_id}/members/3",
    json = {"role":"viewer"},
    headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 404
    assert added_member.json()["detail"] == "User not exist"

def test_non_exist_member_return_404(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        pro_id = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_id)
            .values(plane_id=pro_id)
        )

    added_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 201
    member_id = added_member.json()["User id"]

    with sync_engine.begin() as conn:
        conn.execute(
            delete(models.TenantMembershipDB)
            .where(and_(models.TenantMembershipDB.tenant_id == tenant_id,
                   models.TenantMembershipDB.user_id == member_id))
        )

    added_member = client.patch(
    f"/tenant/{tenant_id}/members/{member_id}",
    json = {"role":"viewer"},
    headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 409
    assert added_member.json()["detail"] == "Member alredy was in tenant"

def test_patch_role_condition_work_correct(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        pro_id = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_id)
            .values(plane_id=pro_id)
        )

    added_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 201
    member_id = added_member.json()["User id"]

    not_added_member = client.patch(
    f"/tenant/{tenant_id}/members/{member_id}",
    json = {"role":"viewer"},
    headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )
    assert not_added_member.status_code == 403