from fastapi import Depends, HTTPException, status
from auth import decode_token
from database import Async_Session
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, select
from schemas.roles import GlobalRole, TenantRole
import models
from models.users import UserDB
import logging

logger = logging.getLogger(__name__)

user_schema = OAuth2PasswordBearer(tokenUrl="/user/login")


async def get_db():
    async with Async_Session() as db:
        yield db


async def get_current_user(
    token: str = Depends(user_schema), db: AsyncSession = Depends(get_db)
):
    payload = decode_token(token)
    if not payload or "email" not in payload:
        logger.warning("Authentication failed: invalid or malformed token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )
    if payload.get("type") != "access":
        logger.warning(
            f"Authentication failed: wrong token type for email {payload.get('email')}"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )
    else:
        result = await db.execute(
            select(UserDB).filter(UserDB.email == payload["email"])
        )
        user = result.scalar_one_or_none()
        if not user:
            logger.warning(
                f"Authentication failed: no user found for email {payload['email']}"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User with that credentials no found",
            )
        return user


async def get_admin_global(user: models.UserDB):
    if user.global_role != GlobalRole.admin:
        logger.warning(
            f"User: {user.email} with {user.global_role} role tried to use global admin endpoint"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="You are not allowed"
        )
    logger.info(f"User: {user.email} using global admin endpoint")
    return True


async def get_owner_admin_tenant(user: models.UserDB, tenant_id: int, db: AsyncSession):
    stmt = await db.execute(
        select(models.TenantMembershipDB).where(
            and_(
                models.TenantMembershipDB.user_id == user.id,
                models.TenantMembershipDB.tenant_id == tenant_id,
            )
        )
    )
    member_db = stmt.scalar_one_or_none()
    if not member_db:
        logger.warning(f"User: {user.email} are not member of {tenant_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="You are not member"
        )

    tenant_role = member_db.tenant_role
    if tenant_role not in (TenantRole.admin, TenantRole.owner):
        logger.warning(
            f"User: {user.email} with {member_db.tenant_role} role tried to use owner/admin endpoint"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="You are not allowed"
        )
    logger.info(f"User: {user.email} using owner/admin endpoint")
    return tenant_role
