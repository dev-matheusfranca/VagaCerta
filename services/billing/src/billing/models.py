import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Subscription(Base):
    __tablename__ = "subscriptions"

    business_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    plan: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    trial_ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Até quando está pago; numa cobrança vencida, o vencimento dela.
    next_due_date: Mapped[date | None]
    payment_url: Mapped[str | None] = mapped_column(String(500))
    asaas_customer_id: Mapped[str | None] = mapped_column(String(50))
    asaas_subscription_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    # O que o Catalog sabe: o worker só chama o Catalog quando isso precisa mudar.
    business_active: Mapped[bool] = mapped_column(default=True)


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    id: Mapped[str] = mapped_column(String(200), primary_key=True)
