from datetime import datetime
from pydantic import BaseModel,ConfigDict
from schemas.roles import TenantRole

class AdminTenantsRESPONSES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id : int
    name : str
    plan : str 
    status : str 
    current_period_end : datetime | None
    created_at : datetime

class UserTenantsRESPONSES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id : int
    name : str
    plan : str 
    status : str 
    current_period_end : datetime | None
    role : TenantRole