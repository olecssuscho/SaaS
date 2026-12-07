from datetime import datetime
from pydantic import BaseModel,ConfigDict
from shemas.roles import TenantRole

class AdminTenantsRESPONCES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id : int
    name : str
    plan : str 
    status : str 
    current_period_end : datetime | None
    created_at : datetime

class UserTenantsRESPONCES(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id : int
    name : str
    plan : str 
    status : str 
    current_period_end : datetime | None
    created_at : datetime
    role : TenantRole