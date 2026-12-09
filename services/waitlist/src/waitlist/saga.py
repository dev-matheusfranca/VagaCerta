from datetime import datetime, timedelta
from uuid import UUID

from opentelemetry import metrics
from sqlalchemy import delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from waitlist.booking_client import BookingClient
from waitlist.events import SlotFreed, offer_event
from waitlist.models import Entry, Offer, OutboxEvent, ProcessedEvent

OFFERS = metrics.get_meter("waitlist").create_counter(
    "vagacerta.waitlist.offers",
    unit="{offer}",
    description="Ofertas da lista de espera por resultado",
)


async def offer_slot(
    session: AsyncSession,
    booking: BookingClient,
    professional_id: UUID,
    starts_at: datetime,
    minutes: int,
) -> Offer | None:
    """Reserva o horário liberado para a primeira pessoa da fila que ainda não o recebeu."""
    already_offered = exists().where(Offer.entry_id == Entry.id, Offer.starts_at == starts_at)
    queue = await session.scalars(
        select(Entry)
        .where(
            Entry.professional_id == professional_id,
            Entry.status == "waiting",
            Entry.window_start <= starts_at,
            Entry.window_end > starts_at,
            ~already_offered,
        )
        .order_by(Entry.created_at)
        .with_for_update(skip_locked=True)
    )
    for entry in queue:
        # O serviço de quem está na fila pode não caber no horário: aí passa para o próximo.
        if hold := await booking.hold(entry, starts_at, minutes):
            offer = Offer(
                entry=entry,
                booking_id=hold.id,
                starts_at=hold.starts_at,
                ends_at=hold.ends_at,
                expires_at=hold.hold_expires_at,
            )
            entry.status = "offered"
            session.add(offer)
            await session.flush()
            session.add(offer_event(offer, "waitlist.offer_created"))
            OFFERS.add(1, {"outcome": "offered"})
            return offer
    return None


async def handle_cancellation(
    event: SlotFreed, session: AsyncSession, booking: BookingClient, minutes: int
) -> None:
    if await session.get(ProcessedEvent, event.event_id):
        return
    session.add(ProcessedEvent(id=event.event_id))
    await offer_slot(session, booking, event.data.professional_id, event.data.starts_at, minutes)
    await session.commit()


async def claim(
    session: AsyncSession, booking: BookingClient, offer_id: UUID, now: datetime
) -> Offer | None:
    offer = await session.get(Offer, offer_id, with_for_update=True)
    if offer and offer.status == "pending" and offer.expires_at > now:
        if await booking.confirm(offer.booking_id):
            settle(session, offer, "claimed", entry_status="booked")
            await session.commit()
    return offer


def settle(session: AsyncSession, offer: Offer, outcome: str, entry_status: str) -> None:
    offer.status, offer.entry.status = outcome, entry_status
    session.add(offer_event(offer, f"waitlist.offer_{outcome}"))
    OFFERS.add(1, {"outcome": outcome})


async def expire_offers(
    session: AsyncSession, booking: BookingClient, now: datetime, minutes: int
) -> None:
    """Compensação da saga: libera a reserva vencida e oferece o horário ao próximo da fila."""
    offers = await session.scalars(
        select(Offer)
        .where(Offer.status == "pending", Offer.expires_at <= now)
        .with_for_update(skip_locked=True)
    )
    for offer in offers:
        if await booking.release(offer.booking_id):
            settle(session, offer, "expired", entry_status="waiting")
            await offer_slot(
                session, booking, offer.entry.professional_id, offer.starts_at, minutes
            )
        else:
            settle(session, offer, "claimed", entry_status="booked")
    await session.commit()


# A fila vale para um dia; passado ele, os contatos de quem esperou só ficam pelo prazo de retenção.
RETENTION = timedelta(days=30)


async def purge_past(session: AsyncSession, now: datetime) -> int:
    cutoff = now - RETENTION
    old_entries = select(Entry.id).where(Entry.window_end < cutoff)
    await session.execute(delete(Offer).where(Offer.entry_id.in_(old_entries)))
    result = await session.execute(delete(Entry).where(Entry.window_end < cutoff))
    await session.execute(delete(OutboxEvent).where(OutboxEvent.published_at < cutoff))
    await session.commit()
    return int(result.rowcount)  # type: ignore[attr-defined]
