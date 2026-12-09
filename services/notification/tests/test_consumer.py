import contextlib
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from testcontainers.community.postgres import PostgresContainer

from notification import scheduler
from notification.consumer import handle_event
from notification.events import (
    BookingCancelled,
    BookingCreated,
    BookingRef,
    BookingRescheduled,
    OfferCreated,
    OfferDetails,
)
from notification.models import Booking
from notification.scheduler import purge_past, send_due_reminders


class Mailbox(list):
    async def __call__(self, message):
        self.append(message["Subject"].split(":")[0])


@pytest.fixture(scope="module")
def sessionmaker():
    with PostgresContainer("postgres:17-alpine", driver="asyncpg") as postgres:
        url = postgres.get_connection_url()
        config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", url)
        command.upgrade(config, "head")
        yield async_sessionmaker(create_async_engine(url), expire_on_commit=False)


@pytest.fixture
async def session(sessionmaker):
    async with sessionmaker() as session:
        yield session
    async with sessionmaker() as cleanup:
        await cleanup.execute(text("TRUNCATE bookings, processed_events"))
        await cleanup.commit()


def created(details):
    return BookingCreated(event_id=uuid4(), type="booking.created", data=details)


def cancelled(details):
    return BookingCancelled(
        event_id=uuid4(), type="booking.cancelled", data=BookingRef(booking_id=details.booking_id)
    )


async def test_new_booking_sends_confirmation_and_schedules_reminder(session, details):
    mailbox = Mailbox()

    await handle_event(created(details), session, mailbox, details.starts_at - timedelta(days=3))

    booking = await session.get(Booking, details.booking_id)
    assert mailbox == ["Agendamento confirmado"]
    assert booking.remind_at == details.starts_at - timedelta(hours=24)


async def test_redelivered_event_is_handled_once(session, details):
    mailbox, event = Mailbox(), created(details)
    now = details.starts_at - timedelta(days=3)

    await handle_event(event, session, mailbox, now)
    await handle_event(event, session, mailbox, now)

    assert mailbox == ["Agendamento confirmado"]


async def test_due_reminder_is_sent_exactly_once(session, details):
    mailbox = Mailbox()
    await handle_event(created(details), session, mailbox, details.starts_at - timedelta(days=3))
    due = details.starts_at - timedelta(hours=23)

    first = await send_due_reminders(session, mailbox, due)
    second = await send_due_reminders(session, mailbox, due)

    assert (first, second) == (1, 0)
    assert mailbox == ["Agendamento confirmado", "Lembrete"]


async def test_cancelled_booking_is_notified_and_not_reminded(session, details):
    mailbox = Mailbox()
    now = details.starts_at - timedelta(days=3)
    await handle_event(created(details), session, mailbox, now)

    await handle_event(cancelled(details), session, mailbox, now)

    assert await send_due_reminders(session, mailbox, details.starts_at) == 0
    assert mailbox == ["Agendamento confirmado", "Agendamento cancelado"]


async def test_rescheduled_booking_is_notified_and_reminded_at_the_new_time(session, details):
    mailbox = Mailbox()
    now = details.starts_at - timedelta(days=3)
    await handle_event(created(details), session, mailbox, now)
    moved = details.model_copy(update={"starts_at": details.starts_at + timedelta(days=1)})

    await handle_event(
        BookingRescheduled(event_id=uuid4(), type="booking.rescheduled", data=moved),
        session,
        mailbox,
        now,
    )

    booking = await session.get(Booking, details.booking_id)
    assert mailbox == ["Agendamento confirmado", "Agendamento remarcado"]
    assert booking.remind_at == moved.starts_at - timedelta(hours=24)


async def test_walk_in_without_e_mail_gets_no_messages(session, details):
    mailbox = Mailbox()
    walk_in = details.model_copy(update={"customer_email": None})
    now = details.starts_at - timedelta(days=3)

    await handle_event(created(walk_in), session, mailbox, now)
    await handle_event(cancelled(walk_in), session, mailbox, now)

    assert mailbox == []
    assert await send_due_reminders(session, mailbox, details.starts_at) == 0


class Recipients(list):
    async def __call__(self, message):
        self.append(message["To"].addresses[0].username)


async def test_owner_is_e_mailed_about_what_customers_do(session, details):
    recipients = Recipients()
    booking = details.model_copy(update={"business_email": "dono@barbearia.com"})
    now = details.starts_at - timedelta(days=3)

    await handle_event(created(booking), session, recipients, now)
    await handle_event(
        BookingRescheduled(event_id=uuid4(), type="booking.rescheduled", data=booking),
        session,
        recipients,
        now,
    )
    await handle_event(cancelled(booking), session, recipients, now)

    assert recipients == ["maria", "dono"] * 3


async def test_owner_is_not_told_about_what_they_did(session, details):
    recipients = Recipients()
    walk_in = details.model_copy(
        update={"business_email": "dono@barbearia.com", "customer_email": None, "by_owner": True}
    )
    now = details.starts_at - timedelta(days=3)

    await handle_event(created(walk_in), session, recipients, now)
    await handle_event(
        BookingCancelled(
            event_id=uuid4(),
            type="booking.cancelled",
            data=BookingRef(booking_id=walk_in.booking_id, by_owner=True),
        ),
        session,
        recipients,
        now,
    )

    assert recipients == []


async def test_waitlist_offer_is_e_mailed(session, details):
    mailbox = Mailbox()
    offer = OfferDetails(
        **details.model_dump(), offer_id=uuid4(), expires_at=details.starts_at - timedelta(days=1)
    )

    await handle_event(
        OfferCreated(event_id=uuid4(), type="waitlist.offer_created", data=offer),
        session,
        mailbox,
        details.starts_at - timedelta(days=2),
    )

    assert mailbox == ["Uma vaga abriu"]


async def test_past_bookings_are_purged_after_the_retention(session, details):
    await handle_event(created(details), session, Mailbox(), details.starts_at - timedelta(days=3))

    kept = await purge_past(session, details.ends_at + timedelta(days=29))
    purged = await purge_past(session, details.ends_at + timedelta(days=31))

    assert (kept, purged) == (0, 1)
    assert await session.get(Booking, details.booking_id) is None


class Stop(Exception):
    pass


class FakeAsyncio:
    """Substitui o `asyncio` do módulo testado: anota as esperas e para o laço na volta `turns`."""

    def __init__(self, turns: int) -> None:
        self.turns = turns
        self.waits: list[float] = []

    async def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        if len(self.waits) == self.turns:
            raise Stop


def fake_sessionmaker():
    return contextlib.nullcontext("session")


async def test_scheduler_sends_reminders_every_turn_and_purges_once_an_hour(monkeypatch):
    reminded, purged = [], []

    async def send_due_reminders(session, publish, now, publish_whatsapp):
        reminded.append(now)
        return 0

    async def purge_past(session, now):
        purged.append(now)
        return 0

    fake = FakeAsyncio(turns=2)
    monkeypatch.setattr(scheduler, "send_due_reminders", send_due_reminders)
    monkeypatch.setattr(scheduler, "purge_past", purge_past)
    monkeypatch.setattr(scheduler, "asyncio", fake)

    with pytest.raises(Stop):
        await scheduler.run_scheduler(fake_sessionmaker, publish=None, publish_whatsapp=None)

    assert len(reminded) == 2
    assert purged == reminded[:1]
    assert fake.waits == [30, 30]
