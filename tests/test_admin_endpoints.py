def test_admin_response_200(client,create_admin):
    res = client.get("/admin/tenants",headers={"Authorization":f"Bearer {create_admin["admin_token"]}"})
    assert res.status_code == 200

def test_admin_response_403(client,create_user):
    res = client.get("/admin/tenants",headers={"Authorization":f"Bearer {create_user["owner_token"]}"})
    assert res.status_code == 403