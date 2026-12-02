from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter

TOPICS = ("booking.events", "waitlist.events")


class BookingDetails(BaseModel):
    booking_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    customer_name: str
    customer_email: str | None
    customer_phone: str | None = None
    business_name: str
    business_address: str
    timezone: str
    professional_name: str
    service_name: str
    price_cents: int
    business_email: str | None = None
    business_phone: str | None = None
    # O dono não recebe aviso do que ele mesmo fez (encaixe, remarcação, cancelamento).
    by_owner: bool = False


class BookingRef(BaseModel):
    booking_id: UUID
    by_owner: bool = False


class BookingCreated(BaseModel):
    event_id: UUID
    type: Literal["booking.created"]
    data: BookingDetails


class BookingRescheduled(BaseModel):
    event_id: UUID
    type: Literal["booking.rescheduled"]
    data: BookingDetails


class BookingCancelled(BaseModel):
    event_id: UUID
    type: Literal["booking.cancelled"]
    data: BookingRef


class OfferDetails(BookingDetails):
    offer_id: UUID
    expires_at: AwareDatetime


class OfferCreated(BaseModel):
    event_id: UUID
    type: Literal["waitlist.offer_created"]
    data: OfferDetails


Event = BookingCreated | BookingRescheduled | BookingCancelled | OfferCreated
event_adapter: TypeAdapter[Event] = TypeAdapter(Annotated[Event, Field(discriminator="type")])
