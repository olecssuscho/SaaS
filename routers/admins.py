from typing import Annotated
from fastapi import APIRouter, Depends, Query
from fastapi_pagination import Page
from schemas.responses import AdminTenantsRESPONSES
from schemas.users import UserMODELS
from schemas.tenants import TenantFilters
from depends import get_current_user, get_db
from sqlalchemy.ext.asyncio import AsyncSession
from services.admins import get_tenants_services, get_tenant_services

router = APIRouter(prefix="/admin", tags=["Admins"])


@router.get("/tenants", response_model=Page[AdminTenantsRESPONSES])
async def get_tenants(
    filters: Annotated[TenantFilters, Query()],
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_tenants_services(
        filters.status, filters.plan, filters.search, user, db
    )


@router.get("/tenant/{id}", response_model=Page[AdminTenantsRESPONSES])
async def get_tenants(
    id: int,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_tenant_services(id, user, db)
