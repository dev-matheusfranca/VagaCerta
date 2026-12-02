from collections import Counter
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from booking.catalog_client import Business
from booking.models import Booking, OutboxEvent, TimeBlock
from booking.seed import (
    BARBERSHOP_ID,
    CLINIC_ID,
    FULL_DAY_BOOKING_ID,
    RECOVERED_BOOKING_ID,
    seed,
)

NOW = datetime(2030, 1, 8, 15, tzinfo=UTC)  # terça-feira, 12h em São Paulo


def business(business_id, professionals, services):
    return Business.model_validate(
        {
            "id": business_id,
            "name": "Demo",
            "address": "Rua Demo, 1",
            "timezone": "America/Sao_Paulo",
            "professionals": [
                {
                    "id": uuid4(),
                    "name": name,
                    "working_hours": [
                        {"weekday": day, "start": start, "end": end}
                        for day in days
                        for start, end in periods
                    ],
                }
                for name, days, periods in professionals
            ],
            "services": [
                {"id": uuid4(), "name": name, "duration_minutes": minutes, "price_cents": price}
                for name, minutes, price in services
            ],
        }
    )


CLINIC = business(
    CLINIC_ID,
    [("Dra. Fernanda Lima", range(5), [("08:00", "12:00"), ("14:00", "18:00")])],
    [("Avaliação", 30, 0), ("Manutenção de aparelho", 30, 12000)],
)
SHOP = business(
    BARBERSHOP_ID,
    [
        ("Rafael Costa", range(1, 6), [("09:00", "12:00"), ("13:30", "19:00")]),
        ("Diego Almeida", range(1, 6), [("10:00", "20:00")]),
    ],
    [
        ("Corte masculino", 30, 4500),
        ("Barba completa", 30, 3500),
        ("Corte + barba", 60, 7000),
        ("Pezinho", 15, 1500),
    ],
)


async def test_barbershop_demo_has_history_agenda_and_a_recovered_slot(database_url):
    sessionmaker = async_sessionmaker(create_async_engine(database_url), expire_on_commit=False)
    async with sessionmaker() as session:
        await session.execute(text("TRUNCATE bookings, outbox, time_blocks"))
        await seed(session, CLINIC, SHOP, NOW)
        await seed(session, CLINIC, SHOP, NOW)  # de novo: não duplica nada

        shop = select(Booking).where(Booking.business_id == BARBERSHOP_ID)
        bookings = (await session.scalars(shop)).all()
        statuses = Counter(b.status for b in bookings)
        events = Counter(
            e.payload["type"]
            for e in await session.scalars(select(OutboxEvent))
            if e.payload["data"]["business_id"] == str(BARBERSHOP_ID)
        )
        full_day = await session.get_one(Booking, FULL_DAY_BOOKING_ID)
        same_day = await session.scalar(
            select(func.count()).where(
                Booking.professional_id == full_day.professional_id,
                func.date(Booking.starts_at) == full_day.starts_at.date(),
            )
        )
        recovered = await session.get_one(Booking, RECOVERED_BOOKING_ID)
        freed = await session.scalar(
            select(Booking.status).where(
                Booking.starts_at == recovered.starts_at, Booking.id != recovered.id
            )
        )
        reasons = Counter((await session.scalars(select(TimeBlock.reason))).all())
        customers = Counter(b.customer_email for b in bookings)
        await session.execute(text("TRUNCATE bookings, outbox, time_blocks"))
        await session.commit()

    past = statuses["completed"] + statuses["no_show"]
    assert 300 < past < 600
    assert 0.08 <= statuses["no_show"] / past <= 0.12
    assert statuses["confirmed"] > 60 and statuses["cancelled"] > 1
    assert events["booking.created"] == len(bookings)
    assert events["booking.completed"] == statuses["completed"]
    assert events["booking.no_show"] == statuses["no_show"]
    assert events["booking.cancelled"] == statuses["cancelled"]
    assert same_day >= 15
    assert recovered.status == "confirmed" and freed == "cancelled"
    assert reasons["Folga"] == 1 and reasons["Almoço"] >= 8
    assert customers.most_common(1)[0][1] >= 20  # cliente fixo volta várias vezes
