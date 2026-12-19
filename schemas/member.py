from typing import Literal
from pydantic import BaseModel, EmailStr
from schemas.roles import TenantRole


class MemberMODELS(BaseModel):

    model_config = {"extra": "forbid"}

    member_email: EmailStr


class MemberRoleMODELS(BaseModel):

    model_config = {"extra": "forbid"}

    role: Literal[TenantRole.member, TenantRole.viewer]
