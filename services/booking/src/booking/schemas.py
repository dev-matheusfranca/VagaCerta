import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, EmailStr, Field


def brazilian_phone(value: str) -> str:
    """Normaliza para E.164 (+55DDXXXXXXXXX), aceitando máscara e o +55 opcional."""
    digits = re.sub(r"\D", "", value)
    if len(digits) in (12, 13) and digits.startswith("55"):
        digits = digits[2:]
    if not re.fullmatch(r"[1-9]{2}9?\d{8}", digits):
        raise ValueError("Informe um telefone com DDD, como (11) 98765-4321")
    return f"+55{digits}"


Phone = Annotated[str, AfterValidator(brazilian_phone)]


class ManualBookingIn(BaseModel):
    professional_id: UUID
    service_id: UUID
    starts_at: AwareDatetime
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: EmailStr | None = None
    customer_phone: Phone | None = None


class BookingIn(ManualBookingIn):
    business_id: UUID
    customer_email: EmailStr
    customer_phone: Phone


class HoldIn(ManualBookingIn):
    business_id: UUID
    customer_email: EmailStr
    hold_minutes: int = Field(ge=1, le=60)


class Booking(ManualBookingIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    business_id: UUID
    ends_at: datetime
    status: Literal["confirmed", "cancelled", "held", "released", "completed", "no_show"]
    hold_expires_at: datetime | None


class CustomerRescheduleIn(BaseModel):
    starts_at: AwareDatetime


class RescheduleIn(CustomerRescheduleIn):
    professional_id: UUID | None = None


class OutcomeIn(BaseModel):
    outcome: Literal["completed", "no_show"]


class Availability(BaseModel):
    slots: list[datetime]


class BlockIn(BaseModel):
    professional_id: UUID | None = None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    reason: str = Field(default="", max_length=120)


class Block(BlockIn):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class CustomerErasureIn(BaseModel):
    # O mesmo contato que identifica o cliente na lista: e-mail ou, sem ele, o telefone.
    contact: str = Field(min_length=3, max_length=254)


class Customer(BaseModel):
    name: str
    email: str | None
    phone: str | None
    bookings: int
    no_shows: int
    last_booking_at: datetime
