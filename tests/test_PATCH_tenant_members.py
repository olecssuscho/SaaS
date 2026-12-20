from datetime import timedelta
import pytest
from auth import create_access_token
from conftest import sync_engine
import models
from sqlalchemy import and_, delete, select, update
from sqlalchemy.exc import SQLAlchemyError
from unittest.mock import patch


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
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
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
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert patched_member.status_code == expected_answer


def test_non_exist_tenant_return_404(client, create_user):
    added_member = client.patch(
        "/tenant/0/members/3",
        json={"role": "viewer"},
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

    patched_member = client.patch(
        f"/tenant/{tenant_id}/members/3",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert patched_member.status_code == 404
    assert patched_member.json()["detail"] == "User not exist"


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
            delete(models.TenantMembershipDB).where(
                and_(
                    models.TenantMembershipDB.tenant_id == tenant_id,
                    models.TenantMembershipDB.user_id == member_id,
                )
            )
        )

    patched_member = client.patch(
        f"/tenant/{tenant_id}/members/{member_id}",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert patched_member.status_code == 409
    assert patched_member.json()["detail"] == "Member alredy was in tenant"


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
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['editor_token']}"},
    )
    assert not_added_member.status_code == 403


def test_admin_cannot_patch_member_to_other_tenant(client, create_user):
    owner_org_1 = client.post(
        "/tenant/register",
        json={"name": "Owner_org_1"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_1.status_code == 200
    tenant_1_id = owner_org_1.json()["id"]
    owner_org_2 = client.post(
        "/tenant/register",
        json={"name": "Owner_org_2"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org_2.status_code == 200
    tenant_2_id = owner_org_2.json()["id"]
    # upgrade plan so the tenant can have more than one member
    with sync_engine.begin() as conn:
        pro_id = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_1_id)
            .values(plane_id=pro_id)
        )
        conn.execute(
            update(models.TenantDB)
            .where(models.TenantDB.id == tenant_2_id)
            .values(plane_id=pro_id)
        )

    added_member_1 = client.post(
        f"/tenant/{tenant_1_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member_1.status_code == 201

    user_1 = added_member_1.json()["User id"]
    # new member
    client.post(
        "/user/register",
        json={
            "email": "member2@test.com",
            "password": "Mass#12345",
            "fullname": "Member2",
        },
    )
    member2 = client.post(
        "/user/login", data={"username": "member2@test.com", "password": "Mass#12345"}
    )
    member2_token = member2.json()["access_token"]

    added_member_2 = client.post(
        f"/tenant/{tenant_2_id}/members",
        json={"member_email": "member2@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member_2.status_code == 201
    user_2 = added_member_2.json()["User id"]

    # Targest for patch
    client.post(
        "/user/register",
        json={
            "email": "target1@test.com",
            "password": "Mass#12345",
            "fullname": "Member2",
        },
    )
    client.post(
        "/user/register",
        json={
            "email": "target2@test.com",
            "password": "Mass#12345",
            "fullname": "Member2",
        },
    )

    target_1 = client.post(
        f"/tenant/{tenant_1_id}/members",
        json={"member_email": "target1@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert target_1.status_code == 201
    target_1_id = target_1.json()["User id"]

    target_2 = client.post(
        f"/tenant/{tenant_2_id}/members",
        json={"member_email": "target2@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert target_2.status_code == 201
    target_2_id = target_2.json()["User id"]

    with sync_engine.begin() as conn:
        conn.execute(
            update(models.TenantMembershipDB)
            .where(
                models.TenantMembershipDB.tenant_id == tenant_1_id,
                models.TenantMembershipDB.user_id == user_1,
            )
            .values(tenant_role="admin")
        )
        conn.execute(
            update(models.TenantMembershipDB)
            .where(
                models.TenantMembershipDB.tenant_id == tenant_2_id,
                models.TenantMembershipDB.user_id == user_2,
            )
            .values(tenant_role="admin")
        )

    not_patched_tenant_1 = client.patch(
        f"/tenant/{tenant_1_id}/members/{target_1_id}",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {member2_token}"},
    )
    assert not_patched_tenant_1.status_code == 403
    patched_tenant_3 = client.patch(
        f"/tenant/{tenant_1_id}/members/{target_1_id}",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['member_token']}"},
    )
    assert patched_tenant_3.status_code == 200

    not_patched_tenant_2 = client.patch(
        f"/tenant/{tenant_2_id}/members/{target_2_id}",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['member_token']}"},
    )
    assert not_patched_tenant_2.status_code == 403
    patched_tenant_4 = client.patch(
        f"/tenant/{tenant_2_id}/members/{target_2_id}",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {member2_token}"},
    )
    assert patched_tenant_4.status_code == 200


def test_validation_role_extra_field(client, create_user):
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

    member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert member.status_code == 201
    member_id = member.json()["User id"]

    # Extra FIELD
    extra_filed = client.patch(
        f"/tenant/{tenant_id}/members/{member_id}",
        json={"role": "viewer", "email": "ss"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert extra_filed.status_code == 422
    # Wrong ROLE
    wrong_role = client.patch(
        f"/tenant/{tenant_id}/members/{member_id}",
        json={"role": "ruler"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert wrong_role.status_code == 422


def test_patch_exception(client, create_user):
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
    member_id = added_member.json()["User id"]

    with patch(
        "services.tenants.AsyncSession.commit", side_effect=SQLAlchemyError(".")
    ):
        patched_tenant = client.patch(
            f"/tenant/{tenant_id}/members/{member_id}",
            json={"role": "viewer"},
            headers={"Authorization": f"Bearer {create_user['owner_token']}"},
        )
    assert patched_tenant.status_code == 500


def test_forbidden_changing_your_own_role(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Owner_org"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    user = client.get(
        "/user/me", headers={"Authorization": f"Bearer {create_user['owner_token']}"}
    )

    member_id = user.json()["id"]

    patched_member = client.patch(
        f"/tenant/{tenant_id}/members/{member_id}",
        json={"role": "viewer"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert patched_member.status_code == 403
    assert patched_member.json()["detail"] == "You cannot change your role"
