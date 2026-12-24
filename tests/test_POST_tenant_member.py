from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import timedelta
from unittest.mock import patch
from sqlalchemy.exc import SQLAlchemyError
import pytest
from sqlalchemy import select, and_, update
from conftest import sync_engine
import models
from auth import create_access_token


def test_add_member_success(client, create_user):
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

    user = client.get(
        "/user/me", headers={"Authorization": f"Bearer {create_user['member_token']}"}
    )
    assert user.status_code == 200
    user_id = user.json()["id"]

    with sync_engine.begin() as conn:
        members_tenant = conn.execute(
            select(models.TenantMembershipDB).where(
                and_(
                    models.TenantMembershipDB.tenant_id == tenant_id,
                    models.TenantMembershipDB.user_id == user_id,
                )
            )
        ).all()
    assert len(members_tenant) == 1
    assert members_tenant[0].tenant_role == "member"


def test_add_member_membership_limit(client, create_user):
    owner_org = client.post(
        "/tenant/register",
        json={"name": "Full_membership"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert owner_org.status_code == 200
    tenant_id = owner_org.json()["id"]

    response = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Membership was alredy full"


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
        headers={"Authorization": f"Bearer {token}"},
    )
    assert added_member.status_code == expected_answer


def test_non_exist_tenant_return_404(client, create_user):
    added_member = client.post(
        "/tenant/0/members",
        json={"member_email": "member@test.com"},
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
        json={"member_email": "meme@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member.status_code == 404


def test_add_role_condition(client, create_user):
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

    not_added_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['member_token']}"},
    )
    assert not_added_member.status_code == 403


def test_admin_cannot_add_member_to_other_tenant(client, create_user):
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

    not_added_tenant_1 = client.post(
        f"/tenant/{tenant_1_id}/members",
        json={"member_email": "editor@test.com"},
        headers={"Authorization": f"Bearer {member2_token}"},
    )
    assert not_added_tenant_1.status_code == 403
    added_tenant_3 = client.post(
        f"/tenant/{tenant_1_id}/members",
        json={"member_email": "editor@test.com"},
        headers={"Authorization": f"Bearer {create_user['member_token']}"},
    )
    assert added_tenant_3.status_code == 201

    not_added_tenant_2 = client.post(
        f"/tenant/{tenant_2_id}/members",
        json={"member_email": "editor@test.com"},
        headers={"Authorization": f"Bearer {create_user['member_token']}"},
    )
    assert not_added_tenant_2.status_code == 403
    added_tenant_4 = client.post(
        f"/tenant/{tenant_2_id}/members",
        json={"member_email": "editor@test.com"},
        headers={"Authorization": f"Bearer {member2_token}"},
    )
    assert added_tenant_4.status_code == 201


def test_member_of_one_tenant_does_not_exist_in_other(client, create_user):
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

    added_member_2 = client.post(
        f"/tenant/{tenant_2_id}/members",
        json={"member_email": "editor@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_member_2.status_code == 201

    with sync_engine.begin() as conn:
        users = conn.execute(
            select(models.UserDB.id, models.UserDB.email)
        ).all()
        memberships_1 = conn.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.tenant_id == tenant_1_id
            )
        ).all()
        memberships_2 = conn.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.tenant_id == tenant_2_id
            )
        ).all()

    user_ids = {email: user_id for user_id, email in users}
    roles_1 = {membership.user_id: membership.tenant_role for membership in memberships_1}
    roles_2 = {membership.user_id: membership.tenant_role for membership in memberships_2}

    assert roles_1 != roles_2
    assert roles_1[user_ids["owner@test.com"]] == "owner"
    assert roles_2[user_ids["owner@test.com"]] == "owner"
    assert roles_1[user_ids["member@test.com"]] == "member"
    assert roles_2[user_ids["editor@test.com"]] == "member"
    assert user_ids["member@test.com"] not in roles_2
    assert user_ids["editor@test.com"] not in roles_1


def test_validation_email_id_extra_field(client, create_user):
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
        
    # URL
    wrong_url = client.post(
        "/tenant/ass/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert wrong_url.status_code == 422
    # EMAIL
    wrong_member = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert wrong_member.status_code == 422
    # Extra FIELD
    extra_filed = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com", "role": "member"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert extra_filed.status_code == 422


def test_member_exist(client, create_user):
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

    added_user = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert added_user.status_code == 201

    existed_user = client.post(
        f"/tenant/{tenant_id}/members",
        json={"member_email": "member@test.com"},
        headers={"Authorization": f"Bearer {create_user['owner_token']}"},
    )
    assert existed_user.status_code == 409

    with sync_engine.begin() as conn:
        users_of_tenant = conn.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.tenant_id == tenant_id
            )
        ).all()

    assert len(users_of_tenant) == 2
    assert users_of_tenant[0].tenant_role == "owner"
    assert users_of_tenant[1].tenant_role == "member"


def test_add_member_concurrent(client, create_user):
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

    barrier = Barrier(2)

    def add_members():
        barrier.wait()
        return client.post(
            f"/tenant/{tenant_id}/members",
            json={"member_email": "member@test.com"},
            headers={"Authorization": f"Bearer {create_user['owner_token']}"},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(add_members) for _ in range(2)]
        results = [f.result() for f in futures]

    c = sorted(r.status_code for r in results)
    assert c == [201, 409]


def test_add_exception(client, create_user):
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

    with patch(
        "services.tenants.AsyncSession.commit", side_effect=SQLAlchemyError(".")
    ):
        added_member = client.post(
            f"/tenant/{tenant_id}/members",
            json={"member_email": "member@test.com"},
            headers={"Authorization": f"Bearer {create_user['owner_token']}"},
        )
    assert added_member.status_code == 500
