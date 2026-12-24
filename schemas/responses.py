from datetime import datetime
from pydantic import BaseModel, ConfigDict
from schemas.roles import TenantRole


class AdminTenantsRESPONSES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    plan: str
    status: str
    current_period_end: datetime | None
    created_at: datetime


class UserTenantsRESPONSES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    plan: str
    status: str
    current_period_end: datetime | None
    role: TenantRole


class TenantMemberRESPONSE(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    user_id: int
    tenant_role: str
    count_of_members : int


class LinkRESPONSES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    original_url: str
    created_by: int
