import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import DateTime, cast, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from notification import emails, whatsapp
from notification.consumer import Publish
from notification.events import BookingDetails
from notification.models import Booking


async def send_due_reminders(
    session: AsyncSession,
    publish: Publish,
    now: datetime,
    publish_whatsapp: whatsapp.Publish | None = None,
) -> int:
    bookings = await session.scalars(
        select(Booking)
        .where(
            Booking.remind_at <= now,
            Booking.reminded_at.is_(None),
            Booking.cancelled_at.is_(None),
        )
        .with_for_update(skip_locked=True)
    )
    sent = 0
    for booking in bookings:
        details = BookingDetails.model_validate(booking.details)
        if details.customer_email:
            await publish(emails.reminder(details))
        if publish_whatsapp is not None:
            await publish_whatsapp(whatsapp.REMINDER, details)
        booking.reminded_at = now
        sent += 1
    await session.commit()
    return sent


# Depois do atendimento, a cópia dos dados do cliente não serve mais para lembretes nem avisos.
RETENTION = timedelta(days=30)


async def purge_past(session: AsyncSession, now: datetime) -> int:
    ends_at = cast(Booking.details["ends_at"].astext, DateTime(timezone=True))
    result = await session.execute(delete(Booking).where(ends_at < now - RETENTION))
    await session.commit()
    return int(result.rowcount)  # type: ignore[attr-defined]


async def run_scheduler(
    sessionmaker: async_sessionmaker[AsyncSession],
    publish: Publish,
    publish_whatsapp: whatsapp.Publish | None,
) -> None:
    last_purge = datetime.min.replace(tzinfo=UTC)
    while True:
        now = datetime.now(UTC)
        async with sessionmaker() as session:
            await send_due_reminders(session, publish, now, publish_whatsapp)
            if now - last_purge > timedelta(hours=1):
                await purge_past(session, now)
                last_purge = now
        await asyncio.sleep(30)
