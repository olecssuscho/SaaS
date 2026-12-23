from pydantic import BaseModel, Field, field_validator


class ChangePasswordSchema(BaseModel):
    old_password: str
    new_password: str = Field(examples=["MyPass#2024"])

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain digit")
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase")
        if not any(c in "!@#$%^&*" for c in v):
            raise ValueError("Password must contain a special character")
        return v
