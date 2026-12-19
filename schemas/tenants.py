from pydantic import BaseModel, Field


class TenantShema(BaseModel):
    model_config = {"extra": "forbid"}
    name: str = Field(max_length=50)


class TenantFilters(BaseModel):

    status: str | None = None
    plan: str | None = None
    search: str | None = Field(
        default=None, max_length=50
    )  # partial search for name e.t.c.
