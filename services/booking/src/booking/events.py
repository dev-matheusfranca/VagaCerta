from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from opentelemetry import propagate

from booking.catalog_client import Business, Professional, Service
from booking.models import Booking, OutboxEvent
from booking.schemas import brazilian_phone

TOPIC = "booking.events"


def _event(booking: Booking, type: str, data: dict[str, Any]) -> OutboxEvent:
    # Guarda o trace da requisição para o relay continuá-lo ao publicar no Kafka.
    trace_context: dict[str, str] = {}
    propagate.inject(trace_context)
    return OutboxEvent(
        topic=TOPIC,
        key=str(booking.id),
        payload={
            "event_id": str(uuid4()),
            "type": type,
            "occurred_at": datetime.now(UTC).isoformat(),
            "data": {"booking_id": str(booking.id), **data},
        },
        trace_context=trace_context,
    )


def _business_phone(phone: str) -> str | None:
    # No Catalog o telefone é texto livre; só vai no evento se for um celular brasileiro válido.
    try:
        return brazilian_phone(phone)
    except ValueError:
        return None


def _details(
    booking: Booking,
    business: Business,
    professional: Professional,
    service: Service,
    by_owner: bool,
) -> dict[str, Any]:
    return {
        "business_id": str(booking.business_id),
        "starts_at": booking.starts_at.isoformat(),
        "ends_at": booking.ends_at.isoformat(),
        "customer_name": booking.customer_name,
        "customer_email": booking.customer_email,
        "customer_phone": booking.customer_phone,
        "business_name": business.name,
        "business_address": business.address,
        "timezone": business.timezone,
        "professional_name": professional.name,
        "service_name": service.name,
        "price_cents": service.price_cents,
        "business_email": business.email or None,
        "business_phone": _business_phone(business.phone),
        "by_owner": by_owner,
    }


def booking_created(
    booking: Booking,
    business: Business,
    professional: Professional,
    service: Service,
    by_owner: bool = False,
) -> OutboxEvent:
    return _event(
        booking, "booking.created", _details(booking, business, professional, service, by_owner)
    )


def booking_rescheduled(
    booking: Booking,
    business: Business,
    professional: Professional,
    service: Service,
    previous_professional_id: UUID,
    previous_starts_at: datetime,
    by_owner: bool = False,
) -> OutboxEvent:
    """Mesmos dados de `booking.created`, mais o horário liberado (para a lista de espera)."""
    return _event(
        booking,
        "booking.rescheduled",
        {
            **_details(booking, business, professional, service, by_owner),
            "previous_professional_id": str(previous_professional_id),
            "previous_starts_at": previous_starts_at.isoformat(),
        },
    )


def booking_cancelled(booking: Booking, by_owner: bool = False) -> OutboxEvent:
    return _event(
        booking,
        "booking.cancelled",
        {
            "business_id": str(booking.business_id),
            "professional_id": str(booking.professional_id),
            "starts_at": booking.starts_at.isoformat(),
            "ends_at": booking.ends_at.isoformat(),
            "customer_phone": booking.customer_phone,
            "by_owner": by_owner,
        },
    )


def booking_outcome(booking: Booking) -> OutboxEvent:
    """Fim do atendimento: `booking.completed` se a pessoa veio, `booking.no_show` se faltou."""
    return _event(
        booking,
        f"booking.{booking.status}",
        {"business_id": str(booking.business_id), "starts_at": booking.starts_at.isoformat()},
    )
