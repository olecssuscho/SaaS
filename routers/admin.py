from typing import Annotated
from fastapi import APIRouter, Depends, Query
from fastapi_pagination import Page
from shemas.responses import TenantsRESPONCES
from shemas.users import UserMODELS
from shemas.tenants import TenantFilters
from depends import get_current_user, get_db
from sqlalchemy.ext.asyncio import AsyncSession
from services.admins import (get_tenants_services)

router = APIRouter(prefix="/admin",tags=["Admins"])

@router.get("/tenants", response_model=Page[TenantsRESPONCES])
async def get_tenants(filters: Annotated[TenantFilters, Query()],user:UserMODELS = Depends(get_current_user),db:AsyncSession = Depends(get_db)):
    return await get_tenants_services(filters.status,filters.plan,filters.search,user,db)

