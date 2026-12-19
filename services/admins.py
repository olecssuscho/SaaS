from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import models
import logging
from fastapi_pagination.ext.sqlalchemy import apaginate
from depends import get_admin_global

logger = logging.getLogger(__name__)


async def get_tenants_services(
    status: str | None,
    plan: str | None,
    search: str | None,
    user: models.UserDB,
    db: AsyncSession,
):
    await get_admin_global(user)
    stmt = (
        select(
            models.TenantDB.id,
            models.TenantDB.name,
            models.PlanDB.name.label("plan"),
            models.StatusDB.name.label("status"),
            models.TenantDB.current_period_end,
            models.TenantDB.created_at,
        )
        .join(models.PlanDB, models.PlanDB.id == models.TenantDB.plane_id)
        .join(
            models.StatusDB, models.StatusDB.id == models.TenantDB.subscription_status
        )
        .order_by(models.TenantDB.id)
    )
    if plan is not None:
        stmt = stmt.where(models.PlanDB.name == plan)

    if status is not None:
        stmt = stmt.where(models.StatusDB.name == status)

    if search is not None:
        escaped = (
            search.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")  # here \\ -> \ due to \ in python means new line
        )
        stmt = stmt.where(models.TenantDB.name.ilike(f"%{escaped}%", escape="\\"))

    logger.info(f"Someone: {user.email} have tried to get tenants")
    return await apaginate(db, stmt)


async def get_tenant_services(id: int, user: models.UserDB, db: AsyncSession):
    await get_admin_global(user)
    stmt = (
        select(
            models.TenantDB.id,
            models.TenantDB.name,
            models.PlanDB.name.label("plan"),
            models.StatusDB.name.label("status"),
            models.TenantDB.current_period_end,
            models.TenantDB.created_at,
        )
        .where(models.TenantDB.id == id)
        .order_by(models.TenantDB.id)
    )

    logger.info(f"Someone: {user.email} have tried to get tenant: {id} ids")
    return await apaginate(db, stmt)
