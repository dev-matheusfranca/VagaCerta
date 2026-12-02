"""Lista de espera da barbearia de demonstração: três pessoas na fila do dia lotado do Diego e a
vaga que a fila já recuperou, com a oferta publicada pelo outbox como numa saga de verdade.
"""

import asyncio
from datetime import UTC, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from waitlist.catalog_client import CatalogClient
from waitlist.config import BOOKING_URL, CATALOG_URL, DATABASE_URL
from waitlist.events import offer_event
from waitlist.models import Entry, Offer

BARBERSHOP_ID = UUID("6384a99a-146a-4b11-8e9b-db99b79e8fd2")
# Criados pelo seed do Booking: um agendamento do dia lotado e o que veio da fila.
FULL_DAY_BOOKING_ID = UUID("3b225f4b-70fc-4f33-9666-9ac683e3bbdc")
RECOVERED_BOOKING_ID = UUID("d2029688-7fe4-4692-ad3a-56ddfc2c2678")
QUEUE = (
    ("Vinícius Moraes", "vinicius.moraes@example.com"),
    ("Caio Henrique Souza", "caio.henrique.souza@example.com"),
    ("Renan Oliveira", "renan.oliveira@example.com"),
)


class BookedSlot(BaseModel):
    professional_id: UUID
    service_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    customer_name: str
    customer_email: str


async def main() -> None:
    shop = await CatalogClient(CATALOG_URL).get_business(BARBERSHOP_ID)
    assert shop, "rode o seed do catálogo antes"
    async with httpx.AsyncClient(base_url=BOOKING_URL, timeout=30) as booking_api:
        responses = [
            await booking_api.get(f"/bookings/{booking_id}")
            for booking_id in (FULL_DAY_BOOKING_ID, RECOVERED_BOOKING_ID)
        ]
    if any(response.status_code == 404 for response in responses):
        return  # a barbearia já tinha agendamentos antes deste seed: não há fila para montar
    full_day, recovered = (
        BookedSlot.model_validate_json(response.raise_for_status().content)
        for response in responses
    )
    tz, now = ZoneInfo(shop.timezone), datetime.now(UTC)
    haircut = next(s for s in shop.services if s.name == "Corte masculino")

    def entry(
        slot: BookedSlot, service_id: UUID, name: str, email: str, status: str, hours_ago: int
    ) -> Entry:
        day = slot.starts_at.astimezone(tz).date()
        professional = next(p for p in shop.professionals if p.id == slot.professional_id)
        service = next(s for s in shop.services if s.id == service_id)
        return Entry(
            id=uuid4(),
            business_id=shop.id,
            professional_id=professional.id,
            service_id=service.id,
            day=day,
            window_start=datetime.combine(day, time(), tz),
            window_end=datetime.combine(day + timedelta(days=1), time(), tz),
            customer_name=name,
            customer_email=email,
            details={
                "business_name": shop.name,
                "business_address": shop.address,
                "timezone": shop.timezone,
                "professional_name": professional.name,
                "service_name": service.name,
                "price_cents": service.price_cents,
            },
            status=status,
            created_at=now - timedelta(hours=hours_ago),
        )

    offer = Offer(
        id=uuid4(),
        entry=entry(
            recovered,
            recovered.service_id,
            recovered.customer_name,
            recovered.customer_email,
            "booked",
            24,
        ),
        booking_id=RECOVERED_BOOKING_ID,
        starts_at=recovered.starts_at,
        ends_at=recovered.ends_at,
        expires_at=now,
        status="claimed",
    )
    # Quem entrou antes na fila fica na frente.
    queue = [
        entry(full_day, haircut.id, name, email, "waiting", len(QUEUE) - position)
        for position, (name, email) in enumerate(QUEUE)
    ]

    engine = create_async_engine(DATABASE_URL)
    async with async_sessionmaker(engine)() as session:
        if not await session.scalar(select(Entry.id).where(Entry.business_id == shop.id).limit(1)):
            session.add_all(
                [
                    *queue,
                    offer,
                    offer_event(offer, "waitlist.offer_created"),
                    offer_event(offer, "waitlist.offer_claimed"),
                ]
            )
            await session.commit()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
