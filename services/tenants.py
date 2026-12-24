from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy import and_, delete, select, func
import models
from depends import get_owner_admin_tenant
from schemas import roles
import logging
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from fastapi_pagination.ext.sqlalchemy import apaginate
import secrets

logger = logging.getLogger(__name__)
ALLOWED_ROLES = [roles.TenantRole.admin,roles.TenantRole.member,roles.TenantRole.owner]

async def create_link(session: AsyncSession, tenant_id: int, url: str, user_id : int) -> models.LinkBD:
    for _ in range(5):
        code = secrets.token_urlsafe(8)
        link = models.LinkBD(tenant_id = tenant_id,code = code,original_url = url, is_active = True, created_by = user_id,expires_at = None) 
        try:
            async with session.begin_nested():
                session.add(link)
        except IntegrityError:
            continue
        await session.commit()
        await session.refresh(link)
        return link
    raise RuntimeError("Could not generate a unique code")

def calc_period_end(plan: models.PlanDB, now: datetime):
    if plan.period_days is None:
        return None
    return now + timedelta(days=plan.period_days)

async def find_plan(db: AsyncSession, name: str = "Free"):
    result = await db.execute(
        select(models.PlanDB).where(
            models.PlanDB.name == name, models.PlanDB.is_active.is_(True)
        )
    )
    plan_db = result.scalar_one_or_none()
    if plan_db is None:
        logger.error(
            f"Someone have tried to register with plan {name}, but it is not exist"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )
    return plan_db


async def find_status(db: AsyncSession, name: str = "active"):
    result = await db.execute(
        select(models.StatusDB).filter(models.StatusDB.name == name)
    )
    status_db = result.scalar_one_or_none()
    if status_db is None:
        logger.error(
            f"Someone have tried to register with status {name}, but it is not exist"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )
    else:
        return status_db


async def register_tenant_services(
    tenant: models.TenantDB, user: models.UserDB, db: AsyncSession
):
    try:
        stmt = await db.execute(
            select(models.TenantDB).filter(models.TenantDB.name == tenant.name)
        )
        tenant_db = stmt.scalar_one_or_none()
        if tenant_db:
            logger.warning(
                f"Someone have tried to register with Company's name {tenant.name}, but it was used"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Company name was used"
            )

        now = datetime.now(timezone.utc)
        user_id = user.id
        # plan's id, period
        plan_db = await find_plan(db)
        plan_id_db = plan_db.id

        # subscription status
        status_ = await find_status(db)
        status_id = status_.id

        added_tenant = models.TenantDB(
            name=tenant.name,
            plane_id=plan_id_db,
            subscription_status=status_id,
            current_period_end=None,
            created_at=now,
        )

        db.add(added_tenant)
        await db.flush()
        tenant_id = added_tenant.id
        tenant_role = roles.TenantRole.owner

        tenant_owner = models.TenantMembershipDB(
            tenant_id=tenant_id,
            user_id=user_id,
            tenant_role=tenant_role,
            created_at=now,
        )

        db.add(tenant_owner)
        await db.commit()
        await db.refresh(added_tenant)
        return added_tenant
    except IntegrityError as e:
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Name was used"
        )
    except (ValueError, SQLAlchemyError) as e:
        await db.rollback()
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


async def get_tenants_services(
    plan: str | None,
    status: str | None,
    search: str | None,
    user: models.UserDB,
    db: AsyncSession,
):
    stmt = (
        select(
            models.TenantDB.id,
            models.TenantDB.name,
            models.PlanDB.name.label("plan"),
            models.StatusDB.name.label("status"),
            models.TenantDB.current_period_end,
            models.TenantMembershipDB.tenant_role.label("role"),
        )
        .join(models.PlanDB, models.PlanDB.id == models.TenantDB.plane_id)
        .join(
            models.StatusDB, models.StatusDB.id == models.TenantDB.subscription_status
        )
        .join(
            models.TenantMembershipDB,
            and_(
                models.TenantMembershipDB.user_id == user.id,
                models.TenantMembershipDB.tenant_id == models.TenantDB.id,
            ),
        )  # forgot about joining condition
        .order_by(models.TenantDB.id)
    )
    if plan is not None:
        stmt = stmt.where(models.PlanDB.name == plan)
    if status is not None:
        stmt = stmt.where(models.StatusDB.name == status)
    if search is not None:
        escaped = search.replace("\\", "\\\\").replace("_", "\\_").replace("%", "\\%")
        stmt = stmt.where(models.TenantDB.name.ilike(f"%{escaped}%", escape="\\"))

    logger.info(f"Someone: {user.email} have tried to get tenants")
    return await apaginate(db, stmt)

async def get_tenant_members_services(
    user: models.UserDB, db: AsyncSession
):
    my_tm = aliased(models.TenantMembershipDB)

    my_tenants = select(my_tm.tenant_id).where(my_tm.user_id == user.id)
    
    stmt = (select(models.TenantMembershipDB.id,
                  models.TenantMembershipDB.tenant_id,
                  models.TenantMembershipDB.user_id,
                  models.TenantMembershipDB.tenant_role,
                  func.count()
                  .over(partition_by = models.TenantMembershipDB.tenant_id)
                  .label("count_of_members"),
                )
                .where(models.TenantMembershipDB.tenant_id.in_(my_tenants))
                .order_by(models.TenantMembershipDB.id)       
            )

    logger.info(f"Someone: {user.email} have tried to get tenants members")
    return await apaginate(db, stmt)

async def add_tenant_member_services(
    tenant_id: int, member: str, user: models.UserDB, db: AsyncSession
):
    try:
        u = await db.execute(select(models.UserDB).where(models.UserDB.email == member))
        u_db = u.scalar_one_or_none()
        if not u_db:
            logger.warning(
                f"Someone {user.email} have tried to add member: {member}, but member does not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Member not exist"
            )

        tenant = await db.execute(
            select(models.TenantDB).where(models.TenantDB.id == tenant_id)
        )
        tenant_db = tenant.scalar_one_or_none()
        if not tenant_db:
            logger.warning(
                f"Someone {user.email} have tried to add member: {member} to a non existed tenant"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
            )

        # get role of user who add member
        await get_owner_admin_tenant(user, tenant_db.id, db)

        m = await db.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.user_id == u_db.id,
                models.TenantMembershipDB.tenant_id == tenant_db.id,
            )
        )
        m_db = m.scalar_one_or_none()
        if m_db:
            logger.warning(
                f"Someone {user.email} have tried to add member: {u_db.email}, but member alredy was in tenant"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member alredy was in tenant",
            )

        plan_member = await db.execute(
            select(models.PlanDB.max_members).where(
                models.PlanDB.id == tenant_db.plane_id
            )
        )
        max_member = plan_member.scalar()

        stmt = await db.execute(
            select(func.count(models.TenantMembershipDB.id))
            .select_from(models.TenantMembershipDB)
            .where(models.TenantMembershipDB.tenant_id == tenant_db.id)
        )
        c_of_m = stmt.scalar()

        if c_of_m >= max_member:
            logger.warning(
                f"Someone {user.email} have tried to add member: {u_db.email}, but membership was alredy full"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Membership was alredy full",
            )

        member = models.TenantMembershipDB(
            tenant_id=tenant_db.id, user_id=u_db.id, tenant_role=roles.TenantRole.member
        )
        db.add(member)
        email_response = u_db.email
        tenant_id_response = tenant_db.id
        member_id = u_db.id
        logger.info(
            f"User {user.email} have added new member {u_db.email} to tenant {tenant_db.id}"
        )
        await db.commit()
        return JSONResponse(
            content={
                "Message": f"User {email_response} was successfully added to tenant {tenant_id_response}",
                "User id": f"{member_id}",
            },
            status_code=status.HTTP_201_CREATED,
            media_type="application/json",
        )
    except IntegrityError as e:
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Already a member"
        )
    except (ValueError, SQLAlchemyError) as e:
        await db.rollback()
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


async def change_tenant_role_services(
    tenant_id: int, member_id: int, role: str, user: models.UserDB, db: AsyncSession
):
    try:
        u = await db.execute(select(models.UserDB).where(models.UserDB.id == member_id))
        u_db = u.scalar_one_or_none()
        if not u_db:
            logger.warning(
                f"Someone {user.email} have tried to change role of {member_id} but it does not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not exist"
            )

        if u_db.id == user.id:
            logger.warning(f"Someone {user.email} have tried to change his role")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot change your role",
            )

        tenant = await db.execute(
            select(models.TenantDB).where(models.TenantDB.id == tenant_id)
        )
        tenant_db = tenant.scalar_one_or_none()
        if not tenant_db:
            logger.warning(
                f"Someone {user.email} have tried change role of {u_db.email} but tenant: {tenant_id} was not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
            )

        # get role of user who add member
        await get_owner_admin_tenant(user, tenant_db.id, db)

        m = await db.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.user_id == u_db.id,
                models.TenantMembershipDB.tenant_id == tenant_db.id,
            )
        )
        m_db = m.scalar_one_or_none()
        if not m_db:
            logger.warning(
                f"Someone {user.email} have tried change role of {u_db.email} but user was not in membership"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member alredy was in tenant",
            )

        email_response = u_db.email
        tenant_id_response = tenant_db.id
        old_role = m_db.tenant_role
        m_db.tenant_role = role
        member_id = u_db.id
        new_role = m_db.tenant_role
        logger.info(
            f"User {user.email} have updated member's role {old_role} to {new_role} related to tenant {tenant_db.id}"
        )
        await db.commit()
        return JSONResponse(
            content={
                "Message": f"User {email_response} role was successfully updated to tenant {tenant_id_response}",
                "User role": f"{new_role}",
            },
            status_code=status.HTTP_200_OK,
            media_type="application/json",
        )
    except (ValueError, SQLAlchemyError) as e:
        await db.rollback()
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


async def delete_tenant_member_services(
    tenant_id: int, member_id: int, user: models.UserDB, db: AsyncSession
):
    try:
        u = await db.execute(select(models.UserDB).where(models.UserDB.id == member_id))
        u_db = u.scalar_one_or_none()
        if not u_db:
            logger.warning(
                f"Someone {user.email} have tried to delete {member_id} but it does not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not exist"
            )

        if u_db.id == user.id:
            logger.warning(f"Someone {user.email} have tried to delete yourself")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot delete yourself",
            )

        tenant = await db.execute(
            select(models.TenantDB).where(models.TenantDB.id == tenant_id)
        )
        tenant_db = tenant.scalar_one_or_none()
        if not tenant_db:
            logger.warning(
                f"Someone {user.email} have tried to delete {member_id} but tenant: {tenant_id} was not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
            )

        # get role of user who add member
        await get_owner_admin_tenant(user, tenant_db.id, db)

        m = await db.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.user_id == u_db.id,
                models.TenantMembershipDB.tenant_id == tenant_db.id,
            )
        )
        m_db = m.scalar_one_or_none()
        if not m_db:
            logger.warning(
                f"Someone {user.email} have tried to delete {member_id} but user was not in membership"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member was not in tenant",
            )

        if m_db.tenant_role == roles.TenantRole.owner:
            logger.warning(
                f"Someone {user.email} have tried to delete {member_id} but user role was {roles.TenantRole.owner}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Change role first",
            )

        member_email = u_db.email

        logger.info(f"User {member_email} have been deleted by {user.email}")
        await db.execute(
            delete(models.TenantMembershipDB).where(
                models.TenantMembershipDB.id == m_db.id
            )
        )
        await db.commit()
        return Response(content="")
    except (ValueError, SQLAlchemyError) as e:
        await db.rollback()
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


async def delete_tenant_member_me_services(
    tenant_id: int,
    user: models.UserDB,
    db: AsyncSession,
):
    try:
        tenant = await db.execute(
            select(models.TenantDB).where(models.TenantDB.id == tenant_id)
        )
        tenant_db = tenant.scalar_one_or_none()
        if not tenant_db:
            logger.warning(
                f"Someone {user.email} have tried to logout from {tenant_id} but tenant was not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
            )

        m = await db.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.user_id == user.id,
                models.TenantMembershipDB.tenant_id == tenant_db.id,
            )
        )
        m_db = m.scalar_one_or_none()
        if not m_db:
            logger.warning(
                f"Someone {user.email} have tried to logout yourself but user was not in membership"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member was not in tenant",
            )

        if m_db.tenant_role == roles.TenantRole.owner:
            logger.warning(
                f"Someone {user.email} have tried to logout yourself but user role was {roles.TenantRole.owner}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Change role first",
            )

        member_email = user.email

        logger.info(f"User {member_email} have logouted by himself")
        await db.execute(
            delete(models.TenantMembershipDB).where(
                models.TenantMembershipDB.id == m_db.id
            )
        )
        await db.commit()
        return Response(content="")
    except (ValueError, SQLAlchemyError) as e:
        await db.rollback()
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


async def add_link_services(
    link: models.LinkBD,
    tenant_id: int,
    user: models.UserDB,
    db: AsyncSession,
):
    try:
        tenant = await db.execute(
            select(models.TenantDB).where(models.TenantDB.id == tenant_id)
        )
        tenant_db = tenant.scalar_one_or_none()
        if not tenant_db:
            logger.warning(
                f"Someone {user.email} have tried to logout from {tenant_id} but tenant was not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
            )

        m = await db.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.user_id == user.id,
                models.TenantMembershipDB.tenant_id == tenant_db.id,
            )
        )
        m_db = m.scalar_one_or_none()
        if not m_db:
            logger.warning(
                f"Someone {user.email} have tried to add link but user was not in membership"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member was not in tenant",
            )

        if m_db.tenant_role not in ALLOWED_ROLES:
            logger.warning(
                f"Someone {user.email} have tried to add link but his role {m_db.tenant_role} too low"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not allowed",
            )

        member_email = user.email

        link = await create_link(db,tenant_id,str(link),user.id)
        logger.info(f"User {member_email} have added link")
        return JSONResponse(
                    content={
                        "Message": f"User {member_email} successfully added link",
                        "id": link.id,
                        "tenant_id": link.tenant_id,
                        "original_url": link.original_url,
                        "created_by": link.created_by                           
                    },
                    status_code=status.HTTP_201_CREATED,
                    media_type="application/json",
                )
    except (ValueError, SQLAlchemyError) as e:
        await db.rollback()
        logger.exception(f"Something went wrong: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


async def get_all_links_services(
    created_by: int | None,
    url: str | None,
    tenant_id : int,
    user: models.UserDB,
    db: AsyncSession,
):
    tenant = await db.execute(
        select(models.TenantDB).where(models.TenantDB.id == tenant_id)
    )
    tenant_db = tenant.scalar_one_or_none()
    if not tenant_db:
        logger.warning(
            f"Someone {user.email} have tried to get all links from {tenant_id} but tenant was not exist"
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
        )
    m = await db.execute(
        select(models.TenantMembershipDB).where(
            models.TenantMembershipDB.user_id == user.id,
            models.TenantMembershipDB.tenant_id == tenant_db.id,
        )
    )
    m_db = m.scalar_one_or_none()
    if not m_db:
        logger.warning(
            f"Someone {user.email} have tried to get all links but user was not in membership"
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Member was not in tenant",
        )
    
    stmt = (
        select(
            models.LinkBD.id,
            models.LinkBD.tenant_id,
            models.LinkBD.original_url,
            models.LinkBD.created_by,
        )
        .where(models.LinkBD.tenant_id == tenant_id)
        .order_by(models.LinkBD.id)
    )
    if created_by is not None:
        stmt = stmt.where(models.LinkBD.created_by == created_by)
    if url is not None:
        escaped = url.replace("\\", "\\\\").replace("_", "\\_").replace("%", "\\%")
        stmt = stmt.where(models.LinkBD.original_url.ilike(f"%{escaped}%", escape="\\"))

    logger.info(f"Someone: {user.email} have tried to get links")
    return await apaginate(db, stmt)

async def get_link_services(
        tenant_id : int,
        id : int,
        user: models.UserDB,
        db: AsyncSession,
    ):
        tenant = await db.execute(
            select(models.TenantDB).where(models.TenantDB.id == tenant_id)
        )
        tenant_db = tenant.scalar_one_or_none()
        if not tenant_db:
            logger.warning(
                f"Someone {user.email} have tried to get link from {tenant_id} but tenant was not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not exist"
            )
        
        m = await db.execute(
            select(models.TenantMembershipDB).where(
                models.TenantMembershipDB.user_id == user.id,
                models.TenantMembershipDB.tenant_id == tenant_db.id,
            )
        )
        m_db = m.scalar_one_or_none()
        if not m_db:
            logger.warning(
                f"Someone {user.email} have tried to get link but user was not in membership"
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member was not in tenant",
            )
        
        link = await db.execute(
            select(models.LinkBD).where(models.LinkBD.id == id)
        )
        link_db = link.scalar_one_or_none()
        if not link_db:
            logger.warning(
                f"Someone {user.email} have tried to get link from {tenant_id} but link was not exist"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Link not exist"
            )
    
        logger.info(f"Someone: {user.email} have tried to get link")
        return link_db
