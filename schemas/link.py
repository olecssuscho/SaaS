from pydantic import BaseModel, Field, field_validator, HttpUrl

HOST_URL = ["http://localhost"]
MAX_LEN = 2048

class LinkSCHEMA(BaseModel):
    model_config = {"extra": "forbid"}

    url: HttpUrl = Field(examples=["http://testhost"])

    @field_validator("url")
    @classmethod
    def validate_link(cls, v: HttpUrl) -> str:
        if len(v) > MAX_LEN:
            raise ValueError("Password must be least than 2048 characters")
        if not v.host not in HOST_URL:
            raise ValueError("Password must start either http or https")
        return v


class LinkFilters(BaseModel):

    created_by: int | None = None
    url: str | None = Field(
        default=None, max_length=50
    )  # partial search for name e.t.c.
