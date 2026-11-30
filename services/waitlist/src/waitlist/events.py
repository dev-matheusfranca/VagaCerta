from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from opentelemetry import propagate
from pydantic import AliasChoices, AwareDatetime, BaseModel, ConfigDict, Field

from waitlist.models import Offer, OutboxEvent

BOOKING_TOPIC = "booking.events"
WAITLIST_TOPIC = "waitlist.events"


class FreedSlot(BaseModel):
    model_config = ConfigDict(validate_by_name=True)

    booking_id: UUID
    # Na remarcação, o horário liberado é o anterior.
    professional_id: UUID = Field(
        validation_alias=AliasChoices("previous_professional_id", "professional_id")
    )
    starts_at: AwareDatetime = Field(
        validation_alias=AliasChoices("previous_starts_at", "starts_at")
    )


class SlotFreed(BaseModel):
    event_id: UUID
    type: Literal["booking.cancelled", "booking.rescheduled"]
    data: FreedSlot


def offer_event(offer: Offer, type: str) -> OutboxEvent:
    trace_context: dict[str, str] = {}
    propagate.inject(trace_context)
    return OutboxEvent(
        trace_context=trace_context,
        topic=WAITLIST_TOPIC,
        key=str(offer.id),
        payload={
            "event_id": str(uuid4()),
            "type": type,
            "occurred_at": datetime.now(UTC).isoformat(),
            "data": {
                "offer_id": str(offer.id),
                "business_id": str(offer.entry.business_id),
                "booking_id": str(offer.booking_id),
                "starts_at": offer.starts_at.isoformat(),
                "ends_at": offer.ends_at.isoformat(),
                "expires_at": offer.expires_at.isoformat(),
                "customer_name": offer.entry.customer_name,
                "customer_email": offer.entry.customer_email,
                "customer_phone": offer.entry.customer_phone,
                **offer.entry.details,
            },
        },
    )
