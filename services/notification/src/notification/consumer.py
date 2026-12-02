import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from email.message import EmailMessage

from aiokafka import AIOKafkaConsumer
from opentelemetry import propagate, trace
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from notification import emails, whatsapp
from notification.domain import remind_at
from notification.events import (
    BookingCreated,
    BookingDetails,
    BookingRescheduled,
    Event,
    OfferCreated,
    event_adapter,
)
from notification.models import Booking, ProcessedEvent

logger = logging.getLogger(__name__)
tracer = trace.get_tracer("notification")

Publish = Callable[[EmailMessage], Awaitable[None]]


async def handle_event(
    event: Event,
    session: AsyncSession,
    publish: Publish,
    now: datetime,
    publish_whatsapp: whatsapp.Publish | None = None,
) -> None:
    # O Kafka entrega at-least-once; o event_id deduplica.
    if await session.get(ProcessedEvent, event.event_id):
        return
    session.add(ProcessedEvent(id=event.event_id))
    # Agendamentos de balcão podem vir sem e-mail: não há para quem mandar.
    if isinstance(event, BookingCreated | BookingRescheduled):
        details = event.data
        # A remarcação sobrescreve o horário guardado e agenda de novo o lembrete.
        await session.merge(
            Booking(
                id=details.booking_id,
                details=details.model_dump(mode="json"),
                remind_at=(
                    remind_at(details.starts_at, now)
                    if details.customer_email or details.customer_phone
                    else None
                ),
                reminded_at=None,
            )
        )
        if details.customer_email:
            write = emails.confirmation if isinstance(event, BookingCreated) else emails.rescheduled
            await publish(write(details))
        if details.business_email and not details.by_owner:
            await publish(emails.owner_notice(event.type, details))
    elif isinstance(event, OfferCreated):
        await publish(emails.offer(event.data))
    elif booking := await session.get(Booking, event.data.booking_id):
        booking.cancelled_at = now
        details = BookingDetails.model_validate(booking.details)
        if details.customer_email:
            await publish(emails.cancellation(details))
        if details.business_email and not event.data.by_owner:
            await publish(emails.owner_notice(event.type, details))
    if publish_whatsapp is not None:
        await whatsapp.notify(event, session, publish_whatsapp)
    await session.commit()


async def consume(
    consumer: AIOKafkaConsumer,
    sessionmaker: async_sessionmaker[AsyncSession],
    publish: Publish,
    publish_whatsapp: whatsapp.Publish | None,
) -> None:
    async for record in consumer:
        try:
            event = event_adapter.validate_json(record.value)
        except ValidationError:
            logger.debug("Skipping event this service does not handle at offset %s", record.offset)
        else:
            carrier = {key: value.decode() for key, value in record.headers}
            with tracer.start_as_current_span(
                f"process {event.type}",
                context=propagate.extract(carrier),
                kind=trace.SpanKind.CONSUMER,
            ):
                async with sessionmaker() as session:
                    await handle_event(event, session, publish, datetime.now(UTC), publish_whatsapp)
        await consumer.commit()
