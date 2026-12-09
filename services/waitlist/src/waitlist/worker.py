import asyncio
import json
import logging
from datetime import UTC, datetime, timedelta

import httpx
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.errors import KafkaError
from opentelemetry import context, propagate, trace
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from waitlist import saga
from waitlist.booking_client import BookingClient, booking_client
from waitlist.config import DATABASE_URL, KAFKA_BOOTSTRAP_SERVERS, OFFER_MINUTES
from waitlist.events import BOOKING_TOPIC, SlotFreed
from waitlist.models import OutboxEvent

Sessionmaker = async_sessionmaker[AsyncSession]
tracer = trace.get_tracer("waitlist")
logger = logging.getLogger(__name__)


async def consume_cancellations(
    consumer: AIOKafkaConsumer, sessionmaker: Sessionmaker, booking: BookingClient
) -> None:
    async for record in consumer:
        try:
            event = SlotFreed.model_validate_json(record.value)
        except ValidationError:
            pass  # outros tipos de evento, ou cancelamentos antigos que ainda não traziam o horário
        else:
            # Continua o trace de quem cancelou, que chega nos cabeçalhos da mensagem.
            carrier = {key: value.decode() for key, value in record.headers}
            with tracer.start_as_current_span(
                f"process {event.type}",
                context=propagate.extract(carrier),
                kind=trace.SpanKind.CONSUMER,
            ):
                async with sessionmaker() as session:
                    await saga.handle_cancellation(event, session, booking, OFFER_MINUTES)
        await consumer.commit()


async def expire_offers(sessionmaker: Sessionmaker, booking: BookingClient) -> None:
    last_purge = datetime.min.replace(tzinfo=UTC)
    while True:
        now = datetime.now(UTC)
        if now - last_purge > timedelta(hours=1):
            async with sessionmaker() as session:
                await saga.purge_past(session, now)
            last_purge = now
        try:
            async with sessionmaker() as session:
                await saga.expire_offers(session, booking, now, OFFER_MINUTES)
        except httpx.HTTPError:
            # O Booking fora do ar só adia a expiração: a próxima volta tenta de novo.
            logger.warning("Booking indisponível ao expirar ofertas", exc_info=True)
        await asyncio.sleep(5)


async def publish_pending(session: AsyncSession, producer: AIOKafkaProducer) -> int:
    events = await session.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.published_at.is_(None))
        .order_by(OutboxEvent.id)
        .limit(100)
        .with_for_update(skip_locked=True)
    )
    published = 0
    for event in events:
        token = context.attach(propagate.extract(event.trace_context))
        try:
            await producer.send_and_wait(
                event.topic, json.dumps(event.payload).encode(), key=event.key.encode()
            )
        finally:
            context.detach(token)
        event.published_at = datetime.now(UTC)
        published += 1
    await session.commit()
    return published


async def relay_outbox(sessionmaker: Sessionmaker, producer: AIOKafkaProducer) -> None:
    while True:
        async with sessionmaker() as session:
            try:
                published = await publish_pending(session, producer)
            except KafkaError:
                logger.warning("Kafka indisponível, tentando de novo", exc_info=True)
                published = 0
        if not published:
            await asyncio.sleep(0.5)


async def main() -> None:
    sessionmaker = async_sessionmaker(create_async_engine(DATABASE_URL), expire_on_commit=False)
    booking = booking_client()
    consumer = AIOKafkaConsumer(
        BOOKING_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        group_id="waitlist",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS, enable_idempotence=True)
    await consumer.start()
    await producer.start()
    try:
        await asyncio.gather(
            consume_cancellations(consumer, sessionmaker, booking),
            expire_offers(sessionmaker, booking),
            relay_outbox(sessionmaker, producer),
        )
    finally:
        await consumer.stop()
        await producer.stop()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    asyncio.run(main())
