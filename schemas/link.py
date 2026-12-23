from pydantic import BaseModel, Field, field_validator, HttpUrl

HOST_URL = ["http","https"]
MAX_LEN = 2048

class ChangePasswordSchema(BaseModel):
    url: HttpUrl = Field(examples=["http://testhost"])

    @field_validator("url")
    @classmethod
    def validate_password(cls, v: HttpUrl) -> str:
        if len(v) > MAX_LEN:
            raise ValueError("Password must be least than 2048 characters")
        if not v.host not in HOST_URL:
            raise ValueError("Password must start either http or https")
        return v
