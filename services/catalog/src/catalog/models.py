import uuid
from datetime import time

from sqlalchemy import ForeignKey, LargeBinary, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def image_url(image_id: uuid.UUID | None) -> str | None:
    return f"/api/catalog/images/{image_id}" if image_id else None


class Image(Base):
    """Logo ou foto. Cada troca cria uma imagem nova, então a URL pode ficar em cache para sempre."""

    __tablename__ = "images"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    content_type: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary)


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(String(500))
    address: Mapped[str] = mapped_column(String(200))
    timezone: Mapped[str] = mapped_column(String(64))
    slug: Mapped[str] = mapped_column(String(60), unique=True)
    phone: Mapped[str] = mapped_column(String(20), default="")
    # Para onde vão os avisos de agendamento ao dono.
    email: Mapped[str] = mapped_column(String(254), default="")
    active: Mapped[bool] = mapped_column(default=True)
    min_advance_minutes: Mapped[int] = mapped_column(default=60)
    max_advance_days: Mapped[int] = mapped_column(default=60)
    cancel_deadline_hours: Mapped[int] = mapped_column(default=2)
    buffer_minutes: Mapped[int] = mapped_column(default=0)
    # sub do dono no Keycloak; nulo nos estabelecimentos criados pelo admin.
    owner_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    logo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("images.id", ondelete="SET NULL"))
    professionals: Mapped[list["Professional"]] = relationship(order_by="Professional.name")
    services: Mapped[list["Service"]] = relationship(order_by="Service.name")

    @property
    def logo_url(self) -> str | None:
        return image_url(self.logo_id)


class Professional(Base):
    __tablename__ = "professionals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    specialty: Mapped[str] = mapped_column(String(80))
    photo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("images.id", ondelete="SET NULL"))
    working_hours: Mapped[list["WorkingHours"]] = relationship(
        lazy="selectin",
        order_by="[WorkingHours.weekday, WorkingHours.start]",
        cascade="all, delete-orphan",
    )

    @property
    def photo_url(self) -> str | None:
        return image_url(self.photo_id)


class WorkingHours(Base):
    __tablename__ = "working_hours"

    id: Mapped[int] = mapped_column(primary_key=True)
    professional_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("professionals.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int]  # 0 = segunda-feira, como date.weekday()
    start: Mapped[time]
    end: Mapped[time]


class Service(Base):
    __tablename__ = "services"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    duration_minutes: Mapped[int]
    price_cents: Mapped[int]
