from conftest import sync_engine
import models
from sqlalchemy import select,update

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