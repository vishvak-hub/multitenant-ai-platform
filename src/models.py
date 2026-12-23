from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int]
    source: Mapped[str]
    external_id: Mapped[str]
    data: Mapped[dict] = mapped_column(JSONB)
    content_hash: Mapped[str | None]
