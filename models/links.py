from datetime import datetime
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import DateTime, ForeignKey, String
from database import Base


class LinkBD(Base):

    __tablename__ = "Links"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("Tenants.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, unique=True
    )
    original_url: Mapped[str] = mapped_column(nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=False)
    expires_at: Mapped[datetime|None] = mapped_column(
        DateTime(timezone=True), default=None, nullable=True
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("Users.id", ondelete="SET NULL"))
