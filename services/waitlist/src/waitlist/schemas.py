import re
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


def brazilian_phone(value: str) -> str:
    """Normaliza para E.164 (+55DDXXXXXXXXX), aceitando máscara e o +55 opcional."""
    digits = re.sub(r"\D", "", value)
    if len(digits) in (12, 13) and digits.startswith("55"):
        digits = digits[2:]
    if not re.fullmatch(r"[1-9]{2}9?\d{8}", digits):
        raise ValueError("Informe um telefone com DDD, como (11) 98765-4321")
    return f"+55{digits}"


class EntryIn(BaseModel):
    business_id: UUID
    professional_id: UUID
    service_id: UUID
    day: date
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: EmailStr
    customer_phone: Annotated[str, AfterValidator(brazilian_phone)] | None = None


class Entry(BaseModel):
    id: UUID
    position: int


class OfferEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_name: str
    details: dict[str, Any]


class Offer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    booking_id: UUID
    status: Literal["pending", "claimed", "expired"]
    starts_at: datetime
    ends_at: datetime
    expires_at: datetime
    entry: OfferEntry
