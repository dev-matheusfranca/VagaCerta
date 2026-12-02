import asyncio
import json
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from functools import partial
from uuid import uuid4

import aio_pika
import httpx
import pytest
from test_consumer import Mailbox, cancelled, created, session, sessionmaker  # noqa: F401
from test_mailer import eventually, rabbitmq_url  # noqa: F401

from notification import whatsapp
from notification.consumer import handle_event
from notification.events import OfferCreated, OfferDetails
from notification.scheduler import send_due_reminders

RETRY_DELAYS = (0.2, 0.2)
PHONE = "+5511999998888"


class Outbox(list):
    async def __call__(self, template, details, notice=""):
        if whatsapp.payload(template, details, notice)["to"]:
            self.append(template)


@pytest.fixture
def customer(details):
    return details.model_copy(update={"customer_phone": PHONE})


def texts(payload):
    return [p["text"] for p in payload["template"]["components"][0]["parameters"]]


def test_payload_is_a_pt_br_template_to_the_customer(customer):
    payload = whatsapp.payload("vagacerta_confirmacao", customer)

    assert payload["to"] == PHONE
    assert payload["template"]["name"] == "vagacerta_confirmacao"
    assert payload["template"]["language"] == {"code": "pt_BR"}
    assert texts(payload) == [
        "Maria",
        "Corte",
        "Barbearia Teste",
        "quarta, 9 de janeiro, às 09:00",
        f"http://localhost:8080/agendamentos/{customer.booking_id}",
    ]


def test_offer_payload_links_to_the_claim_page_and_states_the_deadline(customer):
    offer = OfferDetails(
        **customer.model_dump(),
        offer_id=uuid4(),
        expires_at=customer.starts_at - timedelta(hours=20),
    )

    assert texts(whatsapp.payload("vagacerta_vaga", offer))[4:] == [
        f"http://localhost:8080/ofertas/{offer.offer_id}",
        "13:00",
    ]


async def test_booking_messages_follow_the_e_mails(session, customer):  # noqa: F811
    outbox = Outbox()
    now = customer.starts_at - timedelta(days=3)

    await handle_event(created(customer), session, Mailbox(), now, outbox)
    await handle_event(cancelled(customer), session, Mailbox(), now, outbox)

    assert outbox == ["vagacerta_confirmacao", "vagacerta_cancelamento"]


def test_owner_notice_goes_to_the_business_phone(customer):
    owner = customer.model_copy(update={"business_phone": "+5544999990000"})

    payload = whatsapp.payload(whatsapp.OWNER_NOTICE, owner, "Novo agendamento")

    assert payload["to"] == "+5544999990000"
    assert texts(payload) == [
        "Novo agendamento",
        "Barbearia Teste",
        "Maria Silva",
        "Corte",
        "Rafael Costa",
        "quarta, 9 de janeiro, às 09:00",
    ]


async def test_owner_is_told_on_whatsapp_unless_they_did_it(session, customer):  # noqa: F811
    outbox = Outbox()
    now = customer.starts_at - timedelta(days=3)
    booking = customer.model_copy(update={"business_phone": "+5544999990000"})
    walk_in = booking.model_copy(update={"booking_id": uuid4(), "by_owner": True})

    await handle_event(created(booking), session, Mailbox(), now, outbox)
    await handle_event(cancelled(booking), session, Mailbox(), now, outbox)
    await handle_event(created(walk_in), session, Mailbox(), now, outbox)

    assert outbox == [
        "vagacerta_confirmacao",
        "vagacerta_aviso_dono",
        "vagacerta_cancelamento",
        "vagacerta_aviso_dono",
        "vagacerta_confirmacao",
    ]


async def test_owner_without_phone_gets_nothing_queued(channel, customer):
    await whatsapp.publish(channel, whatsapp.OWNER_NOTICE, customer, "Novo agendamento")

    queue = await channel.get_queue(whatsapp.QUEUE)
    assert await queue.get(fail=False) is None


async def test_waitlist_offer_is_sent(session, customer):  # noqa: F811
    outbox = Outbox()
    offer = OfferDetails(**customer.model_dump(), offer_id=uuid4(), expires_at=customer.starts_at)

    await handle_event(
        OfferCreated(event_id=uuid4(), type="waitlist.offer_created", data=offer),
        session,
        Mailbox(),
        customer.starts_at - timedelta(days=1),
        outbox,
    )

    assert outbox == ["vagacerta_vaga"]


async def test_redelivered_event_and_due_reminder_are_sent_once(session, customer):  # noqa: F811
    outbox, event = Outbox(), created(customer)
    now = customer.starts_at - timedelta(days=3)
    due = customer.starts_at - timedelta(hours=23)

    await handle_event(event, session, Mailbox(), now, outbox)
    await handle_event(event, session, Mailbox(), now, outbox)
    await send_due_reminders(session, Mailbox(), due, outbox)
    await send_due_reminders(session, Mailbox(), due, outbox)

    assert outbox == ["vagacerta_confirmacao", "vagacerta_lembrete"]


@pytest.fixture
async def channel(rabbitmq_url):  # noqa: F811
    connection = await aio_pika.connect_robust(rabbitmq_url)
    channel = await connection.channel()
    await whatsapp.declare_queues(channel, RETRY_DELAYS)
    yield channel
    for queue in (whatsapp.QUEUE, whatsapp.DEAD_LETTER_QUEUE, *map(whatsapp.retry_queue, (1, 2))):
        await channel.queue_delete(queue)
    await connection.close()


@asynccontextmanager
async def worker(channel, handler):
    client = httpx.AsyncClient(
        base_url="https://graph.test/v23.0/123/", transport=httpx.MockTransport(handler)
    )
    task = asyncio.create_task(
        whatsapp.run_worker(channel, partial(whatsapp.send, client), RETRY_DELAYS)
    )
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


async def test_customer_without_phone_gets_nothing_queued(channel, details):
    await whatsapp.publish(channel, "vagacerta_confirmacao", details)

    queue = await channel.get_queue(whatsapp.QUEUE)
    assert await queue.get(fail=False) is None


async def test_queued_message_is_posted_to_the_cloud_api(channel, customer):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"messages": [{"id": "wamid.1"}]})

    await whatsapp.publish(channel, "vagacerta_confirmacao", customer)
    async with worker(channel, handler):
        await eventually(lambda: requests)

    assert str(requests[0].url) == "https://graph.test/v23.0/123/messages"
    assert json.loads(requests[0].content)["to"] == PHONE


async def test_failing_message_is_retried_with_backoff_then_dead_lettered(channel, customer):
    attempts = 0

    def handler(request):
        nonlocal attempts
        attempts += 1
        return httpx.Response(500)

    dead_letters = await channel.get_queue(whatsapp.DEAD_LETTER_QUEUE)
    await whatsapp.publish(channel, "vagacerta_confirmacao", customer)
    async with worker(channel, handler), asyncio.timeout(10):
        while (dead := await dead_letters.get(fail=False)) is None:
            await asyncio.sleep(0.05)

    assert attempts == len(RETRY_DELAYS) + 1
    assert dead.headers["x-failed-attempts"] == 3
