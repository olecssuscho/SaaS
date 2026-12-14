from sqlalchemy import select, and_, update
from conftest import sync_engine
import models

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

    