from typing import Annotated
from fastapi import APIRouter, Depends, Query
from schemas.tenants import TenantFilters, TenantShema
from schemas.users import UserMODELS
from schemas.member import MemberMODELS, MemberRoleMODELS
from schemas.responses import UserTenantsRESPONSES, TenantMemberRESPONSE, LinkRESPONSES
from schemas.link import LinkSCHEMA,LinkFilters
from depends import get_current_user, get_db
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi_pagination import Page
from services.tenants import (
    register_tenant_services,
    get_tenants_services,
    get_tenant_members_services,
    add_tenant_member_services,
    change_tenant_role_services,
    delete_tenant_member_services,
    delete_tenant_member_me_services,
    add_link_services,
    get_all_links_services,
    get_link_services,
)

router = APIRouter(prefix="/tenant", tags=["Tenants"])


@router.post("/register")
async def register_tenant(
    tenant: TenantShema,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await register_tenant_services(tenant, user, db)


@router.get("/tenants", response_model=Page[UserTenantsRESPONSES])
async def get_tenants(
    filters: Annotated[TenantFilters, Query()],
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_tenants_services(
        filters.plan, filters.status, filters.search, user, db
    )


@router.get("/members", response_model=Page[TenantMemberRESPONSE])
async def get_tenants_member(
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_tenant_members_services(user, db)


@router.post("/{tenant_id}/members")
async def add_tenant_member(
    tenant_id: int,
    member: MemberMODELS,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await add_tenant_member_services(tenant_id, member.member_email, user, db)


@router.patch("/{tenant_id}/members/{member_id}")
async def change_tenant_role(
    tenant_id: int,
    member_id: int,
    role: MemberRoleMODELS,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await change_tenant_role_services(tenant_id, member_id, role.role, user, db)


@router.delete("/{tenant_id}/members/{member_id}")
async def delete_tenant_member(
    tenant_id: int,
    member_id: int,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await delete_tenant_member_services(tenant_id, member_id, user, db)


@router.delete("/{tenant_id}/user/me")
async def delete_tenant_member(
    tenant_id: int,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await delete_tenant_member_me_services(tenant_id, user, db)


@router.post("/{tenant_id}/link", response_model=LinkRESPONSES)
async def add_link(
    link: LinkSCHEMA,
    tenant_id: int,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await add_link_services(link.url, tenant_id, user, db)


@router.get("/{tenant_id}/link", response_model=Page[LinkRESPONSES])
async def get_all_links(
    filters: Annotated[LinkFilters, Query()],
    tenant_id: int,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_all_links_services(
        filters.created_by, filters.url, tenant_id, user, db
    )


@router.get("/{tenant_id}/link/{id}", response_model=LinkRESPONSES)
async def get_link(
    tenant_id: int,
    id: int,
    user: UserMODELS = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_link_services(
        tenant_id, id, user, db
    )
