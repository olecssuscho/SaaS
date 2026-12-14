from pydantic import BaseModel, EmailStr

class MemberMODELS(BaseModel):

    model_config = {"extra":"forbid"}

    member_email : EmailStr 