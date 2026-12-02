import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Protocol
from zoneinfo import ZoneInfo

import httpx
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage
from opentelemetry import metrics, propagate, trace
from sqlalchemy.ext.asyncio import AsyncSession

from notification.config import WEB_URL
from notification.emails import MONTHS, OWNER_NOTICES, WEEKDAYS
from notification.events import BookingDetails, Event, OfferDetails
from notification.mailer import _publish
from notification.models import Booking

logger = logging.getLogger(__name__)
tracer = trace.get_tracer("notification")
MESSAGES = metrics.get_meter("notification").create_counter(
    "vagacerta.whatsapp", unit="{message}", description="Mensagens de WhatsApp por resultado"
)

QUEUE = "notification.whatsapp"
DEAD_LETTER_QUEUE = "notification.whatsapp.dead"
TEMPLATES = {
    "booking.created": "vagacerta_confirmacao",
    "booking.cancelled": "vagacerta_cancelamento",
    "booking.rescheduled": "vagacerta_remarcacao",
    "waitlist.offer_created": "vagacerta_vaga",
}
REMINDER = "vagacerta_lembrete"
OWNER_NOTICE = "vagacerta_aviso_dono"


class Publish(Protocol):
    def __call__(
        self, template: str, details: BookingDetails, notice: str = "", /
    ) -> Awaitable[None]: ...


Send = Callable[[bytes], Awaitable[object]]


def payload(template: str, details: BookingDetails, notice: str = "") -> dict[str, Any]:
    """Com `notice`, é o aviso ao dono (OWNER_NOTICE), para o telefone do estabelecimento."""
    tz = ZoneInfo(details.timezone)
    start = details.starts_at.astimezone(tz)
    when = (
        f"{WEEKDAYS[start.weekday()]}, {start.day} de {MONTHS[start.month - 1]}, às {start:%H:%M}"
    )
    to = details.customer_phone
    texts = [details.customer_name.split()[0], details.service_name, details.business_name, when]
    if notice:
        to = details.business_phone
        texts = [
            notice,
            details.business_name,
            details.customer_name,
            details.service_name,
            details.professional_name,
            when,
        ]
    elif isinstance(details, OfferDetails):
        texts += [
            f"{WEB_URL}/ofertas/{details.offer_id}",
            f"{details.expires_at.astimezone(tz):%H:%M}",
        ]
    else:
        texts.append(f"{WEB_URL}/agendamentos/{details.booking_id}")
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "template",
        "template": {
            "name": template,
            "language": {"code": "pt_BR"},
            "components": [
                {"type": "body", "parameters": [{"type": "text", "text": t} for t in texts]}
            ],
        },
    }


async def publish(
    channel: AbstractChannel, template: str, details: BookingDetails, notice: str = ""
) -> None:
    message = payload(template, details, notice)
    if message["to"]:
        await _publish(channel, json.dumps(message).encode(), QUEUE, 0)


async def notify(event: Event, session: AsyncSession, publish: Publish) -> None:
    if isinstance(event.data, BookingDetails):
        details = event.data
    elif booking := await session.get(Booking, event.data.booking_id):
        details = BookingDetails.model_validate(booking.details)
    else:
        return
    await publish(TEMPLATES[event.type], details)
    if event.type in OWNER_NOTICES and not event.data.by_owner:
        await publish(OWNER_NOTICE, details, OWNER_NOTICES[event.type][0])


def retry_queue(failures: int) -> str:
    return f"{QUEUE}.retry.{failures}"


async def declare_queues(channel: AbstractChannel, retry_delays: tuple[float, ...]) -> None:
    await channel.declare_queue(QUEUE, durable=True)
    await channel.declare_queue(DEAD_LETTER_QUEUE, durable=True)
    for failures, delay in enumerate(retry_delays, start=1):
        await channel.declare_queue(
            retry_queue(failures),
            durable=True,
            arguments={
                "x-message-ttl": int(delay * 1000),
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": QUEUE,
            },
        )


async def send(client: httpx.AsyncClient, body: bytes) -> None:
    (await client.post("messages", content=body)).raise_for_status()


async def deliver(
    message: AbstractIncomingMessage,
    channel: AbstractChannel,
    send: Send,
    retry_delays: tuple[float, ...],
) -> None:
    with tracer.start_as_current_span(
        "send whatsapp",
        context=propagate.extract(message.headers),
        kind=trace.SpanKind.CONSUMER,
    ):
        try:
            await send(message.body)
            MESSAGES.add(1, {"outcome": "sent"})
        except httpx.HTTPError as error:
            failures = int(message.headers.get("x-failed-attempts", 0)) + 1  # type: ignore[arg-type]
            retry = failures <= len(retry_delays)
            queue = retry_queue(failures) if retry else DEAD_LETTER_QUEUE
            logger.warning(
                "WhatsApp delivery failed (%s), attempt %s, moving to %s", error, failures, queue
            )
            await _publish(channel, message.body, queue, failures)
            MESSAGES.add(1, {"outcome": "retried" if retry else "dead_lettered"})
    await message.ack()


async def run_worker(channel: AbstractChannel, send: Send, retry_delays: tuple[float, ...]) -> None:
    queue = await channel.get_queue(QUEUE)
    async with queue.iterator() as messages:
        async for message in messages:
            await deliver(message, channel, send, retry_delays)
